"""Chronoproces inspection of the installed WorkflowRunner source."""
import hashlib
import types
from pathlib import Path
import sys
from uuid import uuid4

PINNED = "c69caeefce0214466d24c34a4c2f6ad0498e63335d5d3892991f352e5436b4ce"
UI = """
<section style="margin:1rem;padding:1rem;border:1px solid">
  <h2>Chronoproces</h2>
  <button type="button" id="chrono-inspect">Sprawdź plik WorkflowRunner</button>
  <pre id="chrono-result" aria-live="polite"></pre>
</section>
<script>
document.getElementById('chrono-inspect').onclick = async function () {
  const output = document.getElementById('chrono-result');
  this.disabled = true;
  try {
    const response = await fetch('/api/chronoproces/inspect', {
      method: 'POST', headers: {'Content-Type':'application/json'}, body: '{}'
    });
    const data = await response.json();
    output.textContent = JSON.stringify(data, null, 2);
  } catch (error) {
    output.textContent = String(error);
  } finally {
    this.disabled = false;
  }
};
</script>
"""

def build_probe(adapter, source, state):
    sys.path.insert(0, str(adapter))
    from action_binding import bound_preflight
    from diagnostic_demo import task

    source_bytes = source.read_bytes()
    if hashlib.sha256(source_bytes).hexdigest() != PINNED:
        raise ValueError("WorkflowRunner does not match the tested revision.")
    runner = types.ModuleType("original_tsi_workflow")
    exec(compile(source_bytes, str(source), "exec"), runner.__dict__)
    binding = dict(schema="tsi-chronoproces-action-binding/0.1",
                   workflow_action="inspect", model_action="inspect", effect="read_only")

    class FileInspector:
        def run(self, request):
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            return {"sha256": digest, "observation": "ok" if digest == PINNED else "alarm"}

    def handle(data):
        if data:
            raise ValueError("Unsupported inspection parameters.")
        candidate = task("safe")
        candidate["model_id"] = "tsi-workflow-file-integrity"
        preflight = bound_preflight(candidate, binding)
        result = {"preflight": preflight["status"], "reason": preflight["reason"],
                  "executions": 0}
        if preflight["status"] != "VERIFIED":
            return result

        def verify(request, response):
            with source.open("rb") as stream:
                observed = hashlib.file_digest(stream, "sha256").hexdigest()
            model = candidate["model"]
            start = "normal" if observed == PINNED else "fault"
            expected = {model["observation_map"][next_state]
                        for next_state in model["transitions"][start]["inspect"]}
            return {"passed": observed == response.get("sha256")
                    and response.get("observation") in expected}

        plan = {"schema": "tsi.workflow/1", "goal": "Verify installed WorkflowRunner source",
                "steps": [{"id": "inspect", "effect": "read_only", "verify": "inspect",
                           "request": {"artifact": "tsi_shared/workflow.py"}}]}
        execution = runner.WorkflowRunner(FileInspector(), state, {"inspect": verify},
                                          engine_revision=PINNED)
        outcome = execution.run(uuid4().hex, plan, max_steps=1)
        return {**result, "workflow": outcome["status"], "executions": outcome["executions"],
                "inspection": outcome["records"]["inspect"]["response"],
                "verification": outcome["records"]["inspect"]["verification"]}
    return handle

