"""Regla de cruce de línea virtual (tripwire)."""

from __future__ import annotations

from vigia.geometry import Line, Point, Zone, bbox_anchor, segments_intersect
from vigia.rules.base import FrameContext, Rule, RuleConfig, RuleHit, describe
from vigia.types import Severity


class LineCrossingRule(Rule):
    type = "cruce_linea"
    title = "Cruce de línea virtual"
    description = "Alguien cruza una línea (puerta, reja, pasillo) en el sentido indicado."
    default_severity = Severity.ALTA
    default_cooldown = 10.0
    # margen: cuánto tiene que alejarse la persona de la línea, del otro lado,
    # para que el cruce cuente (fracción de la imagen; 0.05 = 5 %). Evita cruces
    # falsos cuando el recuadro "tiembla" sobre la línea, típico en una puerta
    # pegada al borde de la imagen, donde la persona queda cortada al salir.
    PARAMS = {"categorias": ["persona"], "lineas": [], "direccion": "ambas", "margen": 0.0}
    CHOICES = {"direccion": ("ambas", "entrada", "salida")}
    uses_zones = False

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        # Por persona y línea: lado confirmado (+1 entrada, -1 salida), el último
        # punto visto de ese lado y hasta qué momento de su recorrido se revisó.
        self._state: dict[tuple[int, str], tuple[int, Point, float]] = {}

    @classmethod
    def validate_params(cls, params: dict) -> None:
        super().validate_params(params)
        if not 0.0 <= float(params.get("margen", 0.0)) <= 0.3:
            raise ValueError("'margen' debe estar entre 0 y 0.3 (fracción de la imagen)")

    @classmethod
    def for_camera(cls, cfg: RuleConfig, rule_id: str, zones: dict[str, Zone], lines: dict[str, Line]) -> "Rule | None":
        wanted = cfg.params.get("lineas") or []
        selected = [lines[name] for name in wanted if name in lines] if wanted else list(lines.values())
        if not selected:
            return None
        return cls(cfg, rule_id, [None], selected)

    def evaluate(self, ctx: FrameContext) -> list[RuleHit]:
        direction = self.p["direccion"]
        margin = float(self.p.get("margen") or 0.0)
        hits: list[RuleHit] = []
        for tr in self.relevant(ctx):
            w, h = tr.frame_size
            for line in self.lines:
                key = (tr.id, line.name)
                # Se recorre todo lo que la cámara vio de la persona desde la última
                # vez, incluidas las primeras detecciones, de antes de confirmarla:
                # quien entra rápido ya está adentro cuando se la confirma.
                last_t = self._state[key][2] if key in self._state else float("-inf")
                steps = [(t, bbox_anchor(b)) for t, b in tr.history if t > last_t]
                sense = None
                for t, (ax, ay) in steps:
                    sense = self._step(key, line, (ax / w, ay / h), t, margin) or sense
                if sense is None or direction not in ("ambas", sense):
                    continue
                hits.append(
                    self.hit(
                        f"{describe(tr)} cruzó la línea «{line.name}» ({sense})",
                        key=f"{line.name}:{tr.id}",
                        tracks=[tr],
                        linea=line.name,
                        sentido=sense,
                    )
                )
        alive = {tr.id for tr in ctx.tracks}
        for key in list(self._state):
            if key[0] not in alive:
                del self._state[key]
        return hits

    def _step(self, key: tuple[int, str], line: Line, pos: Point, t: float, margin: float) -> str | None:
        """Avanza un punto del recorrido; devuelve "entrada"/"salida" si cruzó."""
        state = self._state.get(key)
        dist = line.distance(pos)
        if dist == 0:  # justo sobre la línea: se espera al siguiente punto
            if state:
                self._state[key] = (state[0], state[1], t)
            return None
        here = 1 if dist > 0 else -1
        if state is None:
            self._state[key] = (here, pos, t)  # primer punto: de qué lado empezó
            return None
        side, last, _ = state
        if here == side or abs(dist) < margin:
            # Mismo lado, o del otro pero todavía pegado a la línea (puede ser un
            # temblor del recuadro): no cuenta.
            self._state[key] = (side, pos if here == side else last, t)
            return None
        self._state[key] = (here, pos, t)
        if not segments_intersect(last, pos, line.a, line.b):
            return None  # pasó por fuera de los extremos de la línea
        return "entrada" if here > 0 else "salida"
