"""JSON stdin/stdout entry point for the shared matrix engine."""
import json
import sys
from pathlib import Path
from .core import MatrixCore
from .workflow import WorkflowBusy


def main():
    try:
        raw = sys.stdin.read(262145)
        if len(raw) > 262144:
            raise ValueError('Request exceeds 256 KiB.')
        packet = json.loads(raw)
        core = MatrixCore()
        if packet == {'operation':'capabilities'}:
            output = core.capabilities()
        elif isinstance(packet,dict) and packet.get('operation') in ('plan','task'):
            if packet['operation']=='plan':
                output=core.plan(packet['text'],packet.get('context'))
            else:
                from .tasks import TaskService
                output=TaskService(Path(__file__).resolve().parents[1],core).reply(packet['text'],packet.get('context'),session=packet.get('session','cli'),language=packet.get('language','pl'))
                if output is None:output={'status':'needs_clarification','reason':'Nie ustalono obsługiwanego celu.'}
        elif isinstance(packet, dict) and packet.get('operation') == 'workflow':
            folder = Path(__file__).resolve().parents[1]/'runtime/tsi_workflows'
            output = core.workflow_runner(folder).run(packet['task_id'], packet['plan'],
                packet.get('inputs'), max_steps=packet.get('max_steps'))
        else:
            output = core.run(packet)
        print(json.dumps(output, ensure_ascii=True, allow_nan=False))
        return 0
    except WorkflowBusy as error:
        print(json.dumps({'status':'busy', 'state':'U', 'error':str(error)}))
        return 2
    except OSError as error:
        print(json.dumps({'status':'storage_error', 'state':'U', 'error':str(error)}))
        return 1
    except (ValueError, TypeError, KeyError, ZeroDivisionError) as error:
        print(json.dumps({'status': 'invalid_input', 'state': 'U', 'error': str(error)}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
