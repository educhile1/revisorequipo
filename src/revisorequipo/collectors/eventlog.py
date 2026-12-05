"""Consultas al Registro de Eventos de Windows mediante wevtutil.exe."""

from __future__ import annotations

import threading
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any

from revisorequipo.utils import format_dt, run_command_cancellable

_EVENT_NS = "{http://schemas.microsoft.com/win/2004/08/events/event}"


def _strip_ns(tag: str) -> str:
    if tag.startswith("{"):
        return tag.split("}", 1)[1]
    return tag


def _parse_iso_system_time(system_time: str) -> str:
    """Convierte SystemTime UTC ISO-8601 de Windows Event Log a hora local legible."""
    if not system_time:
        return "-"
    raw = system_time.strip()
    try:
        # Normalizar sufijo Z y fraccion de segundos a 6 digitos max
        if raw.endswith("Z"):
            raw = raw[:-1]
            tz = timezone.utc
        else:
            tz = None

        if "." in raw:
            main_part, frac_part = raw.split(".", 1)
            # Podria incluir offset si no terminaba en Z
            offset_part = ""
            for sep in ("+", "-"):
                if sep in frac_part:
                    frac_part, rest = frac_part.split(sep, 1)
                    offset_part = sep + rest
                    break
            frac_part = (frac_part + "000000")[:6]
            raw = f"{main_part}.{frac_part}{offset_part}"

        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None and tz is not None:
            dt = dt.replace(tzinfo=tz)
        if dt.tzinfo is not None:
            dt = dt.astimezone().replace(tzinfo=None)
        return format_dt(dt)
    except Exception:
        return system_time


def parse_wevtutil_xml(xml_text: str) -> list[dict[str, Any]]:
    """Parsea la salida XML de wevtutil.exe qe /f:xml."""
    text = xml_text.strip()
    if not text:
        return []

    wrapped = f"<Events>{text}</Events>"
    try:
        root = ET.fromstring(wrapped)
    except ET.ParseError:
        return []

    parsed: list[dict[str, Any]] = []
    for event_el in root:
        if _strip_ns(event_el.tag) != "Event":
            continue

        event_id = 0
        timestamp = "-"
        provider_name = ""
        computer = ""
        user_id = ""
        named_data: dict[str, str] = {}
        positional_data: list[str] = []
        user_data_fields: dict[str, str] = {}

        for child in event_el:
            cname = _strip_ns(child.tag)
            if cname == "System":
                for sys_el in child:
                    sname = _strip_ns(sys_el.tag)
                    if sname == "Provider":
                        provider_name = sys_el.attrib.get("Name", "")
                    elif sname == "EventID":
                        try:
                            event_id = int((sys_el.text or "0").strip())
                        except ValueError:
                            event_id = 0
                    elif sname == "TimeCreated":
                        timestamp = _parse_iso_system_time(
                            sys_el.attrib.get("SystemTime", "")
                        )
                    elif sname == "Computer":
                        computer = (sys_el.text or "").strip()
                    elif sname == "Security":
                        user_id = sys_el.attrib.get("UserID", "")

            elif cname == "EventData":
                for data_el in child:
                    if _strip_ns(data_el.tag) != "Data":
                        continue
                    val = (data_el.text or "").strip()
                    name_attr = data_el.attrib.get("Name")
                    if name_attr:
                        named_data[name_attr] = val
                    elif val:
                        positional_data.append(val)

            elif cname == "UserData":
                # Algunos eventos (ej. 1102) guardan campos en UserData/<Nodo>/<Campo>
                for sub in child.iter():
                    if sub is child:
                        continue
                    t = (sub.text or "").strip()
                    if t:
                        user_data_fields[_strip_ns(sub.tag)] = t

        parsed.append(
            {
                "event_id": event_id,
                "timestamp": timestamp,
                "provider": provider_name,
                "computer": computer,
                "user_id": user_id,
                "data": named_data,
                "positional": positional_data,
                "user_data": user_data_fields,
            }
        )

    return parsed


def build_xpath_query(
    event_ids: list[int],
    since_dt: datetime,
    provider: str | None = None,
) -> str:
    """Construye consulta XPath para wevtutil."""
    # Convertir since_dt (local naive o aware) a UTC ISO-8601
    local_dt = since_dt
    if local_dt.tzinfo is None:
        local_dt = local_dt.astimezone()
    utc_dt = local_dt.astimezone(timezone.utc)
    utc_iso = utc_dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")

    id_expr = " or ".join(f"EventID={int(eid)}" for eid in event_ids)
    clauses = [f"({id_expr})", f"TimeCreated[@SystemTime>='{utc_iso}']"]
    if provider:
        clauses.append(f"Provider[@Name='{provider}']")

    joined = " and ".join(clauses)
    return f"*[System[{joined}]]"


def query_event_log(
    log_name: str,
    event_ids: list[int],
    since_dt: datetime,
    cancel_event: threading.Event,
    provider: str | None = None,
    max_events: int = 500,
    timeout_sec: float = 25.0,
) -> tuple[list[dict[str, Any]], str | None]:
    """Consulta eventos en un registro de Windows via wevtutil.exe.

    Retorna (eventos, mensaje_error_o_None).
    """
    if cancel_event.is_set():
        return [], None

    xpath = build_xpath_query(event_ids, since_dt, provider=provider)
    args = [
        "wevtutil.exe",
        "qe",
        log_name,
        f"/q:{xpath}",
        "/f:xml",
        "/rd:true",
        f"/c:{max_events}",
    ]

    rc, stdout, stderr, timed_out = run_command_cancellable(
        args, timeout_sec=timeout_sec, cancel_event=cancel_event
    )

    if cancel_event.is_set():
        return [], "Consulta cancelada por el usuario."

    if timed_out:
        return [], f"Tiempo de espera agotado al consultar el registro '{log_name}'."

    if rc != 0:
        err_msg = (stderr or stdout or "").strip()
        lower = err_msg.lower()
        if (
            "access is denied" in lower
            or "acceso denegado" in lower
            or "privilege" in lower
            or "privilegio" in lower
        ):
            return (
                [],
                f"Acceso denegado al registro '{log_name}' (requiere ejecutar como Administrador).",
            )
        if not err_msg:
            err_msg = f"wevtutil fallo con codigo {rc} en '{log_name}'."
        return [], err_msg

    events = parse_wevtutil_xml(stdout)
    return events, None
