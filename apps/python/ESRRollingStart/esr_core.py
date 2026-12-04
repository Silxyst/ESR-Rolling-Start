# ESR Rolling Start v0.6.0 - original, standalone AC Python HUD.
import os
import sys
import math
import time
import ac
import acsys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
import esr_formation as formation

W, H = 340, 300
COLORS = {'neutral': (0.67, 0.73, 0.80, 1), 'green': (0.28, 0.94, 0.55, 1),
          'yellow': (1, 0.79, 0.24, 1), 'red': (1, 0.29, 0.32, 1),
          'blue': (0.20, 0.68, 1, 1), 'white': (0.95, 0.96, 0.98, 1)}
CFG = {'speed': 80., 'speed_tolerance': 0., 'min_gap': 7., 'ideal_gap': 12.,
       'max_gap': 18., 'ideal_tolerance': 2., 'car_length': 4.8, 'lane_tolerance': 2.5, 'max_range': 100., 'lane_gap': 1.8}
app = None
client = None
server_state = None
server_fresh = False
training = False
category = None
limit_active = False
formation_id = None
grid_choice = None
phase_revision = None
formation_type = "single"
lane_side = None
local_revision = None
local_poll = 0.
config_note = ""
labels = {}
buttons = {}
mode = 'idle'
choice = 'AUTO'
locked_id = None
heading = None
last_pos = None
elapsed = 0.
green_elapsed = 0.
view = {'cars': [], 'target': None, 'status': 'PRONTO', 'color': 'neutral', 'speed': None, 'gap': None, 'lat': None, 'distance_color': 'neutral'}


def read_config():
    result = {}
    section = None
    paths = [os.path.join(ROOT, 'settings.ini'), os.path.abspath('apps/python/ESRRollingStart/settings.ini')]
    raw = None
    for path in paths:
        try:
            with open(path, 'rb') as f:
                raw = f.read()
            break
        except Exception as e:
            ac.log('ESR config path: ' + str(path) + ' / ' + repr(e))
    if raw is None:
        raise IOError('settings.ini nao encontrado')
    for line in raw.decode('utf-8').lstrip('\ufeff').splitlines():
        line = line.strip()
        if not line or line.startswith((';', '#')):
            continue
        if line.startswith('[') and line.endswith(']'):
            section = line[1:-1].strip().upper()
            result.setdefault(section, {})
        elif section and '=' in line:
            k, v = line.split('=', 1)
            result[section][k.strip().lower()] = v.strip()
    return result


def finite(v):
    return not math.isnan(v) and not math.isinf(v)


def local_path():
    return os.path.join(os.environ.get('TEMP') or os.environ.get('TMP') or os.path.expanduser('~'), 'ESRRollingStart_training_v060.txt')


def sync_local():
    global local_revision, local_poll, mode, limit_active, locked_id, formation_type, lane_side
    now = time.time()
    if now - local_poll < 0.25:
        return
    local_poll = now
    try:
        try:
            with open(local_path(), 'r') as f:
                stamp, phase, limit, revision, layout = f.read().strip().split('|')
        except (IOError, ValueError):
            bus = getattr(sys.modules.get('_esr_local_bus_v060'), 'state', None)
            if not isinstance(bus, tuple) or len(bus)!=5: raise
            stamp, phase, limit, revision, layout = bus
        if abs(now-float(stamp)) > 5 or phase not in ('idle','formation','aborted','green') or limit not in ('0','1') or layout not in ('single','double'):
            raise ValueError('local state expired or invalid')
        if phase == 'formation' and (local_revision != revision or mode != 'formation'):
            locked_id = choice if isinstance(choice,int) else None
            update_choice()
        if layout != formation_type:
            locked_id = choice if isinstance(choice,int) else None
        formation_type = layout
        lane_side = None
        local_revision = revision
        mode = phase
        limit_active = limit == '1'
        put('connection','v0.6.0 | TREINO - ADMIN LOCAL','yellow')
    except Exception:
        if local_revision is not None:
            mode, limit_active, local_revision = 'formation', False, None
            formation_type, lane_side = 'single', None
            locked_id = choice if isinstance(choice,int) else None
        put('connection','v0.6.0 | TREINO LOCAL' + config_note,'yellow')


def load_config(p):
    proposed = dict(CFG)
    for key in CFG:
        try:
            val = float(p.get('FORMATION', {}).get(key, CFG[key]))
            if finite(val) and (val >= 0 if key == 'speed_tolerance' else val > 0):
                proposed[key] = val
        except (ValueError, TypeError):
            pass
    if not (proposed['min_gap'] <= proposed['ideal_gap'] - proposed['ideal_tolerance'] and
            proposed['ideal_gap'] + proposed['ideal_tolerance'] <= proposed['max_gap'] and
            proposed['max_range'] > proposed['max_gap'] + proposed['car_length']):
        ac.log('ESR Rolling Start: invalid gap settings, using defaults')
        return
    CFG.update(proposed)


def ready():
    return training or server_fresh


def label(key, value, x, y, width, size=12, align='left', color='white'):
    h = ac.addLabel(app, value)
    ac.setPosition(h, x, y)
    ac.setSize(h, width, size + 8)
    ac.setFontSize(h, size)
    ac.setFontAlignment(h, align)
    ac.setFontColor(h, *COLORS[color])
    labels[key] = h
    return h


def put(key, value, color=None):
    ac.setText(labels[key], str(value))
    if color:
        ac.setFontColor(labels[key], *COLORS[color])


def button(key, value, x, y, width, callback):
    h = ac.addButton(app, value)
    ac.setPosition(h, x, y)
    ac.setSize(h, width, 27)
    ac.setFontSize(h, 12)
    ac.addOnClickedListener(h, callback)
    buttons[key] = h


def read_state(i, state):
    try:
        return ac.getCarState(i, state)
    except Exception:
        return None


def pos(i):
    raw = read_state(i, acsys.CS.WorldPosition)
    try:
        if len(raw) == 3 and all(finite(float(v)) for v in raw):
            return tuple(float(v) for v in raw)
    except (TypeError, ValueError):
        pass
    return None


def is_active(i):
    if training:
        try:
            return bool(ac.getDriverName(i))
        except Exception:
            return False
    try:
        return bool(ac.isConnected(i))
    except Exception:
        return True


def name(i):
    try:
        return ac.getDriverName(i) or ('Carro %s' % i)
    except Exception:
        return 'Carro %s' % i


def available_choices():
    return ['AUTO', 'LEADER'] + [i for i in range(1, ac.getCarsCount()) if is_active(i)]


def select(step):
    global choice, locked_id
    if grid_choice is not None:
        return
    options = available_choices()
    index = options.index(choice) if choice in options else 0
    choice = options[(index + step) % len(options)]
    locked_id = choice if isinstance(choice, int) else None
    update_choice()


def previous(*args):
    select(-1)


def next_car(*args):
    select(1)


def update_choice():
    if grid_choice is not None and grid_choice != 'LEADER':
        title = 'SIGA: ' + grid_choice
    elif choice == 'LEADER':
        title = 'LÍDER (SEM ALVO)'
    elif choice == 'AUTO':
        title = 'SIGA: ' + (name(locked_id) if locked_id is not None else 'buscando alvo')
    else:
        title = name(choice)
    put('choice', title[:36])


def get_heading(p, speed):
    global heading, last_pos
    if last_pos is None:
        last_pos = p
        return heading
    dx, dz = p[0]-last_pos[0], p[2]-last_pos[2]
    movement = math.hypot(dx, dz)
    if movement > 40:
        heading = None
        last_pos = p
    elif speed is not None and speed > 2 and movement > 0.12:
        heading = formation.unit(dx, dz)
        last_pos = p
    return heading




def spline_pos(i):
    state = getattr(acsys.CS, 'NormalizedSplinePosition', None)
    if state is None:
        return None
    raw = read_state(i, state)
    try:
        val = float(raw)
        if finite(val):
            return val
    except (TypeError, ValueError):
        pass
    return None


def lap_count(i):
    for attr in ('LapCount', 'CompletedLaps'):
        state = getattr(acsys.CS, attr, None)
        if state is None:
            continue
        raw = read_state(i, state)
        try:
            return int(raw)
        except (TypeError, ValueError):
            pass
    return 0


def track_order_ids():
    items = []
    for i in range(ac.getCarsCount()):
        if i != 0 and not is_active(i):
            continue
        s = spline_pos(i)
        if s is None:
            continue
        items.append((lap_count(i), s, i))
    if len(items) < 2:
        return []
    items.sort(reverse=True)
    return [i for lap, s, i in items]


def slot_lateral(side):
    gap = CFG.get('lane_gap', 1.8)
    if formation_type != 'double':
        return 0.0
    if side == 'ESQUERDA':
        return -gap
    if side == 'DIREITA':
        return gap
    return 0.0


def auto_target_from_order():
    global lane_side
    order = track_order_ids()
    if not order or 0 not in order:
        return None
    index = order.index(0)
    if formation_type == 'double':
        lane_side = formation.lane_side_for_index(index)
    target_index = formation.auto_target_index(index, formation_type)
    if target_index is None:
        return None
    return order[target_index]


def collect():
    global locked_id, view, lane_side
    speed = read_state(0, acsys.CS.SpeedKMH)
    try:
        speed = max(0., float(speed))
        if not finite(speed):
            speed = None
    except (ValueError, TypeError):
        speed = None
    p = pos(0)
    direction = get_heading(p, speed) if p is not None else None
    cars = []
    if p is not None and direction is not None:
        for i in range(1, ac.getCarsCount()):
            if not is_active(i):
                continue
            q = pos(i)
            if q is None or abs(q[1]-p[1]) > 5:
                continue
            lat, longi = formation.relative(p, q, direction)
            if abs(lat) > CFG['max_range'] or abs(longi) > CFG['max_range']:
                continue
            cars.append({'id': i, 'lat': lat, 'long': longi})
    if mode in ('formation', 'aborted') and choice == 'AUTO' and grid_choice is None:
        auto_id = auto_target_from_order()
        if auto_id is not None:
            locked_id = auto_id
            update_choice()
        elif locked_id is None:
            locked_id = formation.select_target(cars, CFG['lane_tolerance'], CFG['max_range'])
            if locked_id is not None:
                update_choice()
    if grid_choice == 'LEADER':
        locked_id = None
    elif grid_choice is not None:
        locked_id = next((i for i in range(1, ac.getCarsCount()) if is_active(i) and name(i) == grid_choice), None)
    target = next((c for c in cars if c['id'] == locked_id), None)
    gap = formation.gap_to((target['lat'], target['long']), CFG['car_length']) if target else None
    lateral = target['lat'] if target else None
    if not ready():
        status, color = 'SEM CONEXÃO - AGUARDE DIREÇÃO', 'red'
    elif category is None:
        status, color = 'CATEGORIA NÃO CADASTRADA', 'yellow'
    elif mode == 'aborted':
        status, color = 'LARGADA ABORTADA - NÃO ACELERE', 'red'
    elif mode == 'formation':
        if direction is None and choice != 'LEADER':
            status, color = 'MOVIMENTE O CARRO PARA CALIBRAR', 'yellow'
        elif locked_id is not None and target is None:
            status, color = 'ALVO FORA DO ALCANCE', 'yellow'
        else:
            status, color = formation.evaluate(speed, gap, lateral, dict(CFG, speed=CFG['speed'] if limit_active else 9999.), choice == 'LEADER')
            if choice == 'LEADER' and not limit_active:
                status, color = 'LÍDER: MANTENHA A FORMAÇÃO', 'green'
    elif mode == 'green':
        status, color = 'BANDEIRA VERDE - ACELERE!', 'green'
    else:
        status, color = 'PRONTO PARA A FORMAÇÃO', 'neutral'
    if ready() and category is not None and limit_active and mode == 'idle':
        status, color = 'AVISO: LIMITE 80 KM/H ATIVO', 'yellow'
    if ready() and category is not None and limit_active and speed is not None and speed > CFG['speed'] + CFG['speed_tolerance'] and mode != 'aborted':
        status, color = 'REDUZA A VELOCIDADE - 80 KM/H', 'red'
    distance_color = formation.distance_color(gap, CFG) if ready() and category is not None and mode in ('formation','aborted') else 'neutral'
    if mode == 'formation' and status == 'MANTENHA A FORMAÇÃO' and distance_color == 'yellow':
        status, color = ('APROXIME-SE DO CARRO ALVO' if gap > CFG['ideal_gap']+CFG['ideal_tolerance'] else 'AFASTE-SE UM POUCO'), 'yellow'
    view = {'cars': cars, 'target': target, 'status': status, 'color': color,
            'speed': speed, 'gap': gap, 'lat': lateral, 'distance_color': distance_color,
            'slot_lat': slot_lateral(lane_side)}
    put('status', status, color)
    update_choice()
    phase_text = {'idle': 'AGUARDANDO', 'formation': ('FILA ÚNICA' if formation_type == 'single' else ('MANTENHA A ' + lane_side if lane_side else 'FILA DUPLA')), 'green': 'BANDEIRA VERDE', 'aborted': 'LARGADA ABORTADA'}[mode] if ready() else 'SEM CONEXÃO'
    if training and mode == 'green': phase_text = 'BANDEIRA VERDE (TREINO)'
    put('phase', phase_text + (' | TREINO LOCAL' if training else (' | '+category if category and ready() else '')), color)
    put('speed', '' if not (ready() and limit_active) else ('--' if speed is None else '%d km/h' % round(speed)), 'red' if ready() and limit_active and speed is not None and speed > CFG['speed'] + CFG['speed_tolerance'] else 'white')
    put('limit', 'LIMITE %d' % CFG['speed'] if ready() and limit_active else '')
    put('gap', ('%.1f m' % max(0.,gap)).replace('.',',') if gap is not None and mode in ('formation','aborted') and ready() else '--', distance_color)
    put('distance_status', {'neutral':'SEM ALVO', 'red':'MUITO PERTO', 'yellow':'DISTÂNCIA REGULAR', 'green':'DISTÂNCIA PERFEITA'}[distance_color], distance_color)
    if not ready():
        put('target', '', 'neutral')
    elif mode == 'formation' and formation_type == 'double' and lane_side:
        put('target', lane_side, color)
    elif mode == 'formation' and lateral is not None:
        put('target', 'ALINHADO' if abs(lateral)<=CFG['lane_tolerance'] else ('DIREITA' if lateral>0 else 'ESQUERDA'), color)
    elif mode == 'formation' and choice == 'LEADER':
        put('target', 'LÍDER')
    else:
        put('target', '')


def quad(x, y, w, h, rgba):
    if w <= 0 or h <= 0:
        return
    ac.glColor4f(*rgba)
    ac.glQuad(x, y, w, h)


def draw_car(x, y, color, player=False):
    w, h = (19, 29) if player else (17, 26)
    quad(x-w/2, y-h/2, w, h, color)
    quad(x-w/2+3, y-h/2+5, w-6, 7, (0.08, 0.12, 0.16, 1))
    quad(x-w/2+3, y+h/2-5, 4, 2, (1, 0.25, 0.24, 1))
    quad(x+w/2-7, y+h/2-5, 4, 2, (1, 0.25, 0.24, 1))


def render(*args):
    # Compact schematic. No CSP/Lua or file bridge required.
    if ready() and category is not None and mode == 'green':
        if _flash_left > 0:
            alpha = 0.85 if int(_flash_left*2) % 2 == 0 else 0.22
            rgba = (0.18, 0.95, 0.37, alpha)
            quad(4,25,332,4,rgba); quad(4,25,4,88,rgba)
            quad(332,25,4,88,rgba); quad(4,109,332,4,rgba)
            for i in range(5):
                x = 82+i*38
                # A small filled disc made of horizontal strips (legacy GL API).
                for dy in range(-11,12):
                    dx = math.sqrt(max(0,121-dy*dy))
                    quad(x-dx,89+dy,2*dx,1,rgba)
        return
    if not ready() or category is None:
        return
    if limit_active and view['speed'] is not None:
        v=view['speed']; col='red' if v>CFG['speed']+CFG['speed_tolerance'] else 'green'
        quad(12,238,316,5,(0.25,0.28,0.3,1))
        quad(12,238,316*min(1.,v/(CFG['speed']*1.25)),5,COLORS[col])
    if mode not in ('formation','aborted'):
        return
    x0,y0,w,h = 86,76,168,130
    cx,cy,sx,sy = 170,178,12.,2.4
    quad(x0,y0,w,h,(0.07,0.09,0.12,0.77))
    for x in (x0+3,x0+w-4): quad(x,y0,1,h,(0.6,0.65,0.7,0.8))
    if formation_type == 'double':
        offset = CFG.get('lane_gap', 1.8) * sx
        for lane_x in (cx-offset, cx+offset):
            for y in range(y0+3,y0+h-5,12): quad(lane_x,y,1,6,(0.6,0.65,0.7,0.45))
    t=view['target']
    if t is not None:
        tx,ty=cx+view.get('slot_lat', t['lat'])*sx,cy-t['long']*sy
        left,right=max(x0+2,tx-19),min(x0+w-2,tx+19)
        for d in range(0,int(CFG['max_gap'])+1,2):
            yy=ty+(CFG['car_length']+d)*sy
            col=formation.distance_color(d,CFG)
            if y0<yy<y0+h-2 and right>left: quad(left,yy,right-left,2,COLORS[col])
    for c in view['cars']:
        x,y=cx+c['lat']*sx,cy-c['long']*sy
        if x0+10<x<x0+w-10 and y0+13<y<y0+h-13:
            draw_car(x,y,(0.9,0.92,0.95,1) if t and c['id']==t['id'] else (0.42,0.47,0.53,1))
    col=view['distance_color']
    draw_car(cx,cy,COLORS[col] if col!='neutral' else COLORS['blue'],True)


def init(app_handle):
    global app, client, training, category, mode, limit_active
    app = app_handle
    ac.setSize(app,W,H)
    ac.setBackgroundOpacity(app,0.20)
    label('phase','v0.6.0 | AGUARDANDO',5,25,330,13,'center','neutral')
    label('status','PRONTO PARA A FORMAÇÃO',5,46,330,14,'center')
    label('gap','--',4,91,78,17,'center')
    label('distance_status','',5,207,330,12,'center','neutral')
    label('speed','',12,222,145,12,'center')
    label('limit','',182,222,145,12,'center')
    label('target','',258,91,77,10,'center','neutral')
    button('prev','<',8,249,30,previous)
    label('choice','ALVO AUTOMÁTICO' ,41,250,258,11,'center')
    button('next','>',302,249,30,next_car)
    label('connection','Conectando à direção...',5,278,330,10,'center','neutral')
    try: ac.addRenderCallback(app,render)
    except Exception as e: ac.log('ESR render: '+repr(e))
    global config_note
    p = {}
    try:
        p = read_config()
    except Exception as e:
        config_note = ' | CFG PADRÃO'
        ac.log('ESR config fallback to LOCAL TRAINING: ' + repr(e))
    net = p.get('NETWORK', {})
    selected_mode = net.get('mode', 'offline').strip().lower()
    try:
        load_config(p)
    except Exception as e:
        ac.log('ESR formation config defaults: ' + repr(e))
    if selected_mode == 'offline':
        training, category, mode, limit_active = True, 'TREINO', 'formation', False
        put('connection', 'v0.6.0 | TREINO LOCAL' + config_note, 'yellow')
    elif selected_mode == 'online':
        try:
            import esr_network as network
            client = network.Client(net.get('url', 'http://127.0.0.1:8765'), '')
            put('connection','v0.6.0 | CONECTANDO','neutral')
        except Exception as e:
            ac.log('ESR online initialization: ' + repr(e))
            put('connection', 'v0.6.0 | REDE: '+str(e)[:30], 'red')
    else:
        put('connection', 'v0.6.0 | MODO INVALIDO NO INI', 'red')
    ac.log('ESR Rolling Start v0.6.0 HUD loaded')


def acUpdate(deltaT):
    global elapsed, green_elapsed, server_fresh
    if app is None:
        return
    elapsed += max(0., deltaT)
    if elapsed < 0.05:
        return
    tick = elapsed
    elapsed = 0.
    try:
        if training:
            sync_local()
        elif client is not None:
            sync_server()
    except Exception as e:
        ac.log('ESR Rolling Start sync: '+repr(e))
        server_fresh = False
        put('status','FALHA DE SINCRONIZAÇÃO','red')
        update_green(tick)
        refresh_visibility()
        return
    try:
        collect()
    except Exception as e:
        ac.log('ESR Rolling Start telemetry: '+repr(e))
        status = {'green':'BANDEIRA VERDE - ACELERE!', 'aborted':'LARGADA ABORTADA'}.get(mode, 'TELEMETRIA INDISPONÍVEL')
        if limit_active and mode not in ('green','aborted'): status = 'AVISO: LIMITE 80 KM/H ATIVO'
        color = 'green' if mode == 'green' and ready() and category is not None else 'red'
        view.update(cars=[], target=None, gap=None, speed=None, distance_color='neutral',status=status,color=color)
        put('status',status,color)
        put('phase',{'idle':'AGUARDANDO','formation':'FORMAÇÃO','green':'BANDEIRA VERDE','aborted':'LARGADA ABORTADA'}[mode] if ready() else 'SEM CONEXÃO',color)
        put('gap','--','neutral')
        put('distance_status','SEM TELEMETRIA','neutral')
        put('speed','--' if limit_active else '')
        put('target','')
        put('limit',str(int(CFG['speed'])) if ready() and limit_active else '--')
    update_green(tick)
    refresh_visibility()


def sync_server():
    global server_state, server_fresh, category, limit_active, mode
    global formation_id, grid_choice, choice, locked_id, phase_revision, formation_type, lane_side
    state, fresh, auth, message = client.snapshot()
    server_fresh = fresh and state is not None
    if not server_fresh:
        put('connection','v0.6.0 | SEM CONEXÃO - SEM COMANDOS','red')
        return
    server_state=state
    driver=name(0)
    try: model=ac.getCarName(0)
    except Exception: model=''
    cats=state['categories']
    new_category=state.get('drivers',{}).get(driver) or {str(k).lower():v for k,v in state.get('car_models',{}).items()}.get(str(model).lower())
    if new_category not in cats: new_category=next(iter(cats)) if len(cats)==1 else None
    if new_category is None:
        category=None; mode='idle'; limit_active=False
        put('connection','Sem categoria | '+str(model)[:24],'yellow'); return
    s=cats[new_category]
    new_type=s.get('layout','single')
    changed=(new_category!=category or s['formation_id']!=formation_id or new_type!=formation_type)
    formation_type=new_type
    category=new_category; mode=s['phase']; limit_active=s['limit']; formation_id=s['formation_id']
    if changed:
        grid_choice=None; choice='AUTO'; locked_id=None
        lanes=state.get('grid',{}).get(category,[])
        lane_side=None
        if formation_type=='single' and lanes:
            lanes=[[lane[i] for i in range(max(map(len,lanes))) for lane in lanes if i<len(lane)]]
        for li,lane in enumerate(lanes):
            if driver in lane:
                index=lane.index(driver)
                grid_choice=lane[index-1] if index else 'LEADER'
                choice='LEADER' if index==0 else 'AUTO'
                if formation_type=='double' and len(lanes)==2:
                    lane_side='ESQUERDA' if li==0 else 'DIREITA'
                break
        update_choice()
    put('connection','v0.6.0 | CONECTADO | '+category+' | '+('GRID FIXO' if grid_choice is not None else 'ALVO LOCAL'),'green')


def acShutdown():
    if client: client.close()


_last_bridge = 0.
_bridge_error = False
_previous_phase = None
_flash_left = 0.

def update_green(dt):
    global _previous_phase, _flash_left
    phase = mode if ready() and category is not None else 'unavailable'
    if phase == 'green' and _previous_phase == 'formation':
        _flash_left = 3.
    elif phase != 'green':
        _flash_left = 0.
    else:
        _flash_left = max(0., _flash_left - dt)
    _previous_phase = phase


_window_collapsed = None
_chrome_failures = set()


def window_call(method, *args):
    # Older AC builds can omit a window styling method. Keep updates alive.
    try:
        getattr(ac, method)(app, *args)
    except Exception as e:
        if method not in _chrome_failures:
            _chrome_failures.add(method)
            ac.log('ESR HUD window: ' + method + ': ' + repr(e))


def refresh_window(collapsed):
    global _window_collapsed
    if _window_collapsed != collapsed:
        # Do not disable the app: it must keep polling for the next formation.
        # Collapse its native window after the flash, and restore the same app.
        window_call('setSize', 1 if collapsed else W, 1 if collapsed else H)
        _window_collapsed = collapsed
    # The stock app title/icon/border are separate from the HUD background.
    # Reapply while active or collapsed, since AC can reset chrome on hover.
    window_call('drawBorder', 0)
    window_call('setTitle', '')
    window_call('setIconPosition', 0, -10000)
    window_call('setBackgroundOpacity', 0.0 if collapsed else 0.20)


def refresh_visibility():
    # Hide formation contents after green; keep app registered for later sessions.
    released=ready() and category is not None and mode=='green'
    active=ready() and category is not None and mode in ('formation','aborted')
    show_flash=released and _flash_left>0
    for key,h in labels.items():
        visible=(not released and (key in ('phase','status','connection') or active or (ready() and category is not None and limit_active and key in ('speed','limit')))) or (show_flash and key in ('phase','status'))
        if key in ('speed','limit') and not limit_active: visible=False
        try: ac.setVisible(h,int(visible))
        except Exception:
            if not visible: ac.setText(h,'')
    for h in buttons.values():
        try: ac.setVisible(h,int(active))
        except Exception: pass
    refresh_window(released and not show_flash)
    # Keep diagnostic labels on inactive/connection error states; no stale green.
