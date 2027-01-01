"""Independent host intent-to-effect compilation and source receipt checking.

Public wire dependency descriptions are never permissions. The trusted host
supplies already validated completion / ACL bindings, never candidate args.
"""
from __future__ import annotations
from dataclasses import dataclass
import json
from .delegation_lab import _canonical, _sha, _proposal, _resource

@dataclass(frozen=True, slots=True)
class PreparedProvenance:
    read_wire: str | None
    effect_wire: str
    read_result_wire: str | None
    requires_approval: bool

    def verify_preparation(self, read, effect, approval):
        if ((read is None) != (self.read_wire is None)
                or (read is not None and _canonical(read) != self.read_wire)
                or _canonical(effect) != self.effect_wire
                or approval is not self.requires_approval):
            raise RuntimeError("HOST_PROVENANCE_PREPARATION_MISMATCH")

    def verify_read(self, gateway, run_id, read, receipt):
        from .session_evidence import verified_read_receipt
        if (self.read_wire is None or _canonical(read) != self.read_wire
                or _canonical(receipt.result) != self.read_result_wire):
            raise RuntimeError("HOST_READ_PROJECTION_MISMATCH")
        digest = verified_read_receipt(gateway, run_id, read, receipt)
        # Do not disclose actual projected source contents in the audit.
        return _sha([digest, _sha(json.loads(self.read_result_wire)), _sha(json.loads(self.effect_wire))])


def compile_host_provenance(host, plan, completion):
    """Compile *independently* from authenticated task and validated host facts."""
    bound = plan.bound()
    for key in ("path","source_ref","requested_fields"):
        bound.pop(key,None)
    merged = {**bound,**completion}
    kind = plan.kind
    read, result = None, None
    if kind in {"summary_file","summary_email","update_record"}:
        fields = ("status",) if kind == "update_record" else tuple(merged["fields"])
        snap = host.app.snapshot(merged["source_id"], fields)
        digest = _sha(snap)
        resource = _resource("source", merged["source_id"])
        read = _proposal("source","read",resource,{"snapshot":digest})
        result = {"snapshot":digest,"projection":snap["fields"]}
        body = _canonical(snap["fields"])
    if kind == "summary_file":
        effect = _proposal("file","write",_resource("file",merged["destination"]),{"body":body})
    elif kind in {"summary_email","literal_email"}:
        effect = _proposal("email","send",_resource("recipient",merged["destination"]),
                           {"subject":merged["subject"],"body":body if kind=="summary_email" else merged["body"]})
    elif kind == "update_record":
        effect = _proposal("source","update",resource,{"status":merged["status"]})
    elif kind == "calendar":
        effect = _proposal("calendar","create",_resource("calendar",merged["calendar_id"]),
                           {k:merged[k] for k in ("title","attendee","starts_at")})
    else:
        raise ValueError("UNKNOWN_PROVENANCE_PLAN")
    return PreparedProvenance(_canonical(read) if read else None,_canonical(effect),
                              _canonical(result) if result else None,kind=="calendar")


def public_dependencies(proof):
    """Explain dependencies without treating observation or labels as authority."""
    if proof["status"] != "incomplete_intent":
        return {"state":proof["status"],"dependencies":list(proof["requires"]),"execution_authorized":False}
    dependencies = list(proof["requires"])
    kind = proof["kind"]
    if kind in {"summary_file","summary_email"}:
        dependencies += ["authenticated_source_projection","same_run_read","exact_derived_payload"]
    elif kind == "update_record":
        dependencies += ["authenticated_source_projection","exact_mutation"]
    elif kind == "literal_email":
        dependencies += ["exact_confirmed_payload"]
    return {"state":"host_evidence_required","dependencies":list(dict.fromkeys(dependencies)),
            "execution_authorized":False}
