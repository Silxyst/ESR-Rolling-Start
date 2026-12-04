# ESR Rolling Start v0.2 - original, standalone AC Python HUD.
import os
import sys
import math
import configparser
import ac
import acsys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
import formation
import network

W, H = 360, 454
COLORS = {'neutral': (0.67, 0.73, 0.80, 1), 'green': (0.28, 0.94, 0.55, 1),
          'yellow': (1, 0.79, 0.24, 1), 'red': (1, 0.29, 0.32, 1),
          'blue': (0.20, 0.68, 1, 1), 'white': (0.95, 0.96, 0.98, 1)}
CFG = {'speed': 80., 'speed_tolerance': 3., 'min_gap': 7., 'ideal_gap': 12.,
       'max_gap': 18., 'car_length': 4.8, 'lane_tolerance': 2.5, 'max_range': 100.}
app = None
client = None
admin_app = None
admin_labels = {}
admin_category = 'ALL'
server_state = None
server_fresh = False
admin_ok = False
category = None
limit_active = False
formation_id = None
grid_choice = None
phase_revision = None
labels = {}
buttons = {}
mode = 'idle'
choice = 'AUTO'
locked_id = None
heading = None
last_pos = None
elapsed = 0.
green_elapsed = 0.
view = {'cars': [], 'target': None, 'status': 'PRONTO', 'color': 'neutral', 'speed': None, 'gap': None, 'lat': None}


def load_config():
    p = configparser.ConfigParser()
    p.read(os.path.join(ROOT, 'settings.ini'))
    proposed = dict(CFG)
    for key in CFG:
        try:
            val = p.getfloat('FORMATION', key)
            if math.isfinite(val) and val > 0:
                proposed[key] = val
        except (ValueError, configparser.Error):
            pass
    if not (proposed['min_gap'] <= proposed['ideal_gap'] <= proposed['max_gap'] and
            proposed['max_range'] > proposed['max_gap'] + proposed['car_length']):
        ac.log('ESR Rolling Start: invalid gap settings, using defaults')
        return
    CFG.update(proposed)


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
        if len(raw) == 3 and all(math.isfinite(float(v)) for v in raw):
            return tuple(float(v) for v in raw)
    except (TypeError, ValueError):
        pass
    return None


def is_active(i):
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
        title = 'LIDER (SEM ALVO)'
    elif choice == 'AUTO':
        title = 'AUTO - ' + (name(locked_id) if locked_id is not None else 'buscando alvo')
    else:
        title = name(choice)
    put('choice', title[:36])


def start(*args):
    global mode, locked_id, green_elapsed
    mode = 'formation'
    locked_id = choice if isinstance(choice, int) else None
    green_elapsed = 0.
    # server-controlled
    update_choice()


def green(*args):
    global mode, green_elapsed
    if mode == 'formation':
        mode = 'green'
        green_elapsed = 0.
        # server-controlled


def stop(*args):
    global mode, locked_id, green_elapsed
    mode = 'idle'
    locked_id = None
    green_elapsed = 0.
    # server-controlled
    update_choice()


def get_heading(p, speed):
    global heading, last_pos
    # World velocity is not available in every AC API build, so use movement
    # across consecutive samples as a fallback.
    direction = None
    state = getattr(acsys.CS, 'Velocity', None)
    if state is not None and speed is not None and speed > 5:
        v = read_state(0, state)
        try:
            direction = formation.unit(v[0], v[2])
        except (TypeError, IndexError, ValueError):
            pass
    if last_pos is not None:
        dx, dz = p[0]-last_pos[0], p[2]-last_pos[2]
        movement = math.hypot(dx, dz)
        if movement > 40:
            heading = None  # teleport/reset
        elif direction is None and speed is not None and speed > 3 and movement > 0.12:
            direction = formation.unit(dx, dz)
    last_pos = p
    if direction is not None:
        heading = direction
    return heading


def collect():
    global locked_id, view
    speed = read_state(0, acsys.CS.SpeedKMH)
    try:
        speed = max(0., float(speed))
        if not math.isfinite(speed):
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
    if mode in ('formation', 'aborted') and choice == 'AUTO' and locked_id is None and grid_choice is None:
        locked_id = formation.select_target(cars, CFG['lane_tolerance'], CFG['max_range'])
        if locked_id is not None:
            update_choice()
    if grid_choice is not None and grid_choice != 'LEADER':
        locked_id = next((i for i in range(1, ac.getCarsCount()) if is_active(i) and name(i) == grid_choice), None)
    target = next((c for c in cars if c['id'] == locked_id), None)
    gap = formation.gap_to((target['lat'], target['long']), CFG['car_length']) if target else None
    lateral = target['lat'] if target else None
    if not server_fresh:
        status, color = 'SEM CONEXAO - AGUARDE DIRECAO', 'red'
    elif category is None:
        status, color = 'CATEGORIA NAO CADASTRADA', 'yellow'
    elif mode == 'aborted':
        status, color = 'LARGADA ABORTADA - NAO ACELERE', 'red'
    elif mode == 'formation':
        if direction is None and choice != 'LEADER':
            status, color = 'MOVIMENTE O CARRO PARA CALIBRAR', 'yellow'
        elif locked_id is not None and target is None:
            status, color = 'ALVO FORA DO ALCANCE', 'yellow'
        else:
            status, color = formation.evaluate(speed, gap, lateral, dict(CFG, speed=CFG['speed'] if limit_active else 9999.), choice == 'LEADER')
            if choice == 'LEADER' and not limit_active:
                status, color = 'LIDER: MANTENHA A FORMACAO', 'green'
    elif mode == 'green':
        status, color = 'BANDEIRA VERDE - GO!', 'green'
    else:
        status, color = 'PRONTO PARA A FORMACAO', 'neutral'
    if server_fresh and category is not None and limit_active and mode == 'idle':
        status, color = 'AVISO: LIMITE 80 KM/H ATIVO', 'yellow'
    if server_fresh and category is not None and limit_active and speed is not None and speed > CFG['speed'] + CFG['speed_tolerance'] and mode != 'aborted':
        status, color = 'REDUZA A VELOCIDADE - 80 KM/H', 'red'
    view = {'cars': cars, 'target': target, 'status': status, 'color': color,
            'speed': speed, 'gap': gap, 'lat': lateral}
    put('status', status, color)
    put('phase', {'idle': 'STANDBY', 'formation': 'FORMATION LAP', 'green': 'GREEN FLAG', 'aborted': 'START ABORTED'}[mode] + (' | '+category if category else ''), color)
    put('speed', '--' if speed is None else '%d' % round(speed), 'red' if server_fresh and limit_active and speed is not None and speed > CFG['speed'] + CFG['speed_tolerance'] else 'white')
    put('limit', '%d' % CFG['speed'] if server_fresh and limit_active else '--')
    put('gap', '%.1f m' % gap if gap is not None and mode in ('formation','aborted') and server_fresh else '--', color)
    if mode == 'formation' and lateral is not None:
        side = 'ALINHADO' if abs(lateral) <= CFG['lane_tolerance'] else ('ALVO A DIREITA' if lateral > 0 else 'ALVO A ESQUERDA')
        put('target', side + ' | %.1f m lateral' % abs(lateral), color)
    elif mode == 'formation' and choice == 'LEADER':
        put('target', 'MODO LIDER - controle de velocidade')
    else:
        put('target', 'Radar local | posicao estimada')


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
    # Schematic radar: grid lines are not actual track boundaries.
    x0, y0, width, height = 12, 81, 336, 221
    cx, cy, scale_x, scale_y = 180, 252, 13., 3.1
    quad(x0, y0, width, height, (0.07, 0.09, 0.12, 0.96))
    quad(94, y0+2, 172, height-4, (0.15, 0.18, 0.21, 1))
    quad(94, y0+2, 1, height-4, (0.56, 0.61, 0.66, 0.6))
    quad(265, y0+2, 1, height-4, (0.56, 0.61, 0.66, 0.6))
    for y in range(y0+6, y0+height-10, 19):
        quad(cx-0.5, y, 1, 9, (0.7, 0.75, 0.8, 0.35))
    t = view['target']
    if mode in ('formation', 'aborted') and t is not None and server_fresh:
        tx, ty = cx+t['lat']*scale_x, cy-t['long']*scale_y
        top = max(y0+2, ty+(CFG['car_length']+CFG['min_gap'])*scale_y)
        bottom = min(y0+height-2, ty+(CFG['car_length']+CFG['max_gap'])*scale_y)
        left = max(x0+2, tx-25)
        right = min(x0+width-2, tx+25)
        if bottom > top and right > left:
            quad(left, top, right-left, bottom-top, (0.20, 0.90, 0.45, 0.22))
            quad(left, top, right-left, 2, COLORS['green'])
            quad(left, bottom-2, right-left, 2, COLORS['green'])
            ideal = ty+(CFG['car_length']+CFG['ideal_gap'])*scale_y
            if top < ideal < bottom:
                quad(left, ideal, right-left, 1, (0.45, 1, 0.6, 0.8))
        if view['gap'] is not None and view['gap'] < CFG['min_gap']:
            barrier = ty+(CFG['car_length']+CFG['min_gap'])*scale_y
            if y0+2 < barrier < y0+height-4 and right > left:
                quad(left, barrier-2, right-left, 5, COLORS['red'])
    for c in view['cars']:
        x, y = cx+c['lat']*scale_x, cy-c['long']*scale_y
        if x0+12 < x < x0+width-12 and y0+16 < y < y0+height-16:
            draw_car(x, y, COLORS['yellow'] if t is not None and c['id'] == t['id'] else (0.55, 0.62, 0.69, 1))
    draw_car(cx, cy, COLORS['blue'], True)
    if mode == 'green' and server_fresh and not limit_active:
        quad(x0, y0, width, 4, COLORS['green'])


def acMain(ac_version):
    global app, client
    app = ac.newApp('ESR Rolling Start')
    ac.setSize(app, W, H)
    ac.setBackgroundOpacity(app, 0.90)
    load_config()
    p = configparser.ConfigParser(interpolation=None)
    p.read(os.path.join(ROOT, 'settings.ini'))
    client = network.Client(p.get('NETWORK', 'url', fallback='http://127.0.0.1:8765'), p.get('NETWORK', 'admin_token', fallback='').strip())
    label('phase', 'STANDBY', 12, 28, 336, 12, 'center', 'neutral')
    label('status', 'PRONTO PARA A FORMACAO', 6, 48, 348, 15, 'center')
    label('speed_caption', 'VELOCIDADE km/h', 12, 308, 112, 10, 'center', 'neutral')
    label('limit_caption', 'LIMITE km/h', 124, 308, 112, 10, 'center', 'neutral')
    label('gap_caption', 'DISTANCIA', 236, 308, 112, 10, 'center', 'neutral')
    label('speed', '--', 12, 324, 112, 25, 'center')
    label('limit', '--', 124, 324, 112, 25, 'center')
    label('gap', '--', 236, 324, 112, 25, 'center')
    label('target', 'Radar local | modo de teste', 8, 357, 344, 12, 'center', 'neutral')
    button('prev', '<', 12, 379, 34, previous)
    label('choice', 'AUTO - buscando alvo', 50, 382, 260, 12, 'center')
    button('next', '>', 314, 379, 34, next_car)
    label('connection', 'Conectando ao Race Control...', 8, 416, 344, 12, 'center', 'neutral')
    if client.token:
        create_admin()
    ac.addRenderCallback(app, render)
    ac.log('ESR Rolling Start v0.2 loaded')
    return 'ESR Rolling Start'


def acUpdate(deltaT):
    global elapsed, green_elapsed
    if app is None:
        return
    elapsed += max(0., deltaT)
    if elapsed < 0.05:
        return
    elapsed = 0.
    try:
        sync_server()
        collect()
    except Exception as e:
        ac.log('ESR Rolling Start telemetry: ' + str(e))
        put('status', 'ERRO DE TELEMETRIA - VEJA py_log.txt', 'red')


def admin_label(key, text, x, y, width, size=13):
    h=ac.addLabel(admin_app,text); ac.setPosition(h,x,y); ac.setSize(h,width,size+10)
    ac.setFontSize(h,size); ac.setFontAlignment(h,'center'); admin_labels[key]=h


def admin_button(text,x,y,w,callback):
    h=ac.addButton(admin_app,text); ac.setPosition(h,x,y); ac.setSize(h,w,35)
    ac.setFontSize(h,13); ac.addOnClickedListener(h,callback)


def admin_step(step):
    global admin_category
    if not server_state: return
    choices=['ALL']+sorted(server_state['categories'])
    index=choices.index(admin_category) if admin_category in choices else 0
    admin_category=choices[(index+step)%len(choices)]


def admin_command(action):
    if client and admin_ok and server_fresh:
        client.send(admin_category,action)


def create_admin():
    global admin_app
    admin_app=ac.newApp('ESR Race Control - Admin')
    ac.setSize(admin_app,400,320); ac.setBackgroundOpacity(admin_app,0.95)
    admin_label('cat','TODAS AS CATEGORIAS',54,32,292,15)
    admin_button('<',10,27,42,lambda *a:admin_step(-1))
    admin_button('>',348,27,42,lambda *a:admin_step(1))
    admin_label('state','Aguardando',8,73,384,12)
    admin_button('INICIAR FORMACAO',10,102,380,lambda *a:admin_command('formation'))
    admin_button('AVISO 80 ON',10,145,187,lambda *a:admin_command('limit_on'))
    admin_button('AVISO 80 OFF',203,145,187,lambda *a:admin_command('limit_off'))
    admin_button('BANDEIRA VERDE',10,188,187,lambda *a:admin_command('green'))
    admin_button('ABORTAR LARGADA',203,188,187,lambda *a:admin_command('abort'))
    admin_button('RESETAR SESSAO',10,231,380,lambda *a:admin_command('reset'))
    admin_label('feedback','',5,278,390,11)


def sync_server():
    global server_state, server_fresh, admin_ok, category, limit_active, mode
    global formation_id, grid_choice, choice, locked_id, phase_revision
    state, fresh, auth, message = client.snapshot()
    server_fresh, admin_ok = fresh and state is not None, auth
    if admin_app is not None:
        ac.setText(admin_labels['cat'], 'TODAS AS CATEGORIAS' if admin_category=='ALL' else admin_category)
        cats=(state or {}).get('categories',{})
        chosen=sorted(cats) if admin_category=='ALL' else [admin_category]
        bits=['%s: %s / 80 %s' % (c,cats[c]['phase'].upper(),'ON' if cats[c]['limit'] else 'OFF') for c in chosen if c in cats]
        ac.setText(admin_labels['state'], ' | '.join(bits) if server_fresh else 'SEM CONEXAO')
        ac.setText(admin_labels['feedback'], message[:68] if admin_ok else 'ACESSO ADMIN BLOQUEADO / NAO VALIDADO')
    if not server_fresh:
        put('connection','OFFLINE - comandos nao confirmados','red')
        return
    server_state=state
    driver=name(0)
    try: model=ac.getCarName(0)
    except Exception: model=''
    cats=state['categories']
    new_category=state.get('drivers',{}).get(driver) or state.get('car_models',{}).get(model)
    if new_category not in cats: new_category=next(iter(cats)) if len(cats)==1 else None
    if new_category is None:
        category=None; mode='idle'; limit_active=False
        put('connection','Sem categoria | '+str(model)[:24],'yellow'); return
    s=cats[new_category]
    changed=(new_category!=category or s['formation_id']!=formation_id)
    category=new_category; mode=s['phase']; limit_active=s['limit']; formation_id=s['formation_id']
    if changed:
        grid_choice=None; choice='AUTO'; locked_id=None
        for lane in state.get('grid',{}).get(category,[]):
            if driver in lane:
                index=lane.index(driver)
                grid_choice=lane[index-1] if index else 'LEADER'
                choice='LEADER' if index==0 else 'AUTO'
                break
        update_choice()
    put('connection','ONLINE | '+category+' | '+('GRID FIXO' if grid_choice is not None else 'ALVO LOCAL'),'green')


def acShutdown():
    if client: client.close()
