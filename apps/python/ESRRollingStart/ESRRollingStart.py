# ESR Rolling Start v0.6.0: register the HUD before importing optional modules.
import ac

_core = None
_window = None

def _log(message):
    try:
        ac.log('ESR Rolling Start: ' + str(message))
    except Exception:
        pass

def acMain(ac_version):
    global _core, _window
    _window = ac.newApp('ESRRollingStart')
    try:
        ac.setSize(_window, 340, 300)
        import os
        import sys
        root = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else os.path.abspath('apps/python/ESRRollingStart')
        if root not in sys.path:
            sys.path.insert(0, root)
        import esr_core
        esr_core.init(_window)
        _core = esr_core
    except Exception as e:
        _log('HUD initialization failed: ' + repr(e))
        try:
            import traceback
            _log(traceback.format_exc())
        except Exception:
            pass
        try:
            ac.setSize(_window, 360, 120)
            label = ac.addLabel(_window, 'v0.6.0 ERRO: ' + str(e)[:90])
            ac.setPosition(label, 8, 35)
            ac.setSize(label, 344, 65)
        except Exception:
            pass
    return 'ESRRollingStart'

def acUpdate(deltaT):
    if _core is not None:
        _core.acUpdate(deltaT)

def acShutdown():
    if _core is not None:
        _core.acShutdown()
