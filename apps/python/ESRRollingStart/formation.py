# Compatible with Assetto Corsa's Python 3.3 runtime.
import math


def unit(x, z):
    n = math.hypot(x, z)
    return (x / n, z / n) if n > 0.01 else None


def relative(origin, point, heading):
    dx, dz = point[0] - origin[0], point[2] - origin[2]
    hx, hz = heading
    # AC world coordinates are Y-up. Positive lateral = right of travel.
    return dx * hz - dz * hx, dx * hx + dz * hz


def gap_to(point, car_length):
    return point[1] - car_length


def select_target(cars, lane_tolerance, max_range):
    candidates = [c for c in cars if c['long'] > 0 and c['long'] <= max_range
                  and abs(c['lat']) <= lane_tolerance]
    if not candidates:
        return None
    return min(candidates, key=lambda c: c['long'])['id']


def evaluate(speed, gap, lateral, cfg, leader=False):
    if speed is None:
        return 'SEM TELEMETRIA', 'neutral'
    if speed > cfg['speed'] + cfg['speed_tolerance']:
        return 'REDUZA A VELOCIDADE', 'red'
    if leader:
        if speed < max(0, cfg['speed'] - cfg['speed_tolerance']):
            return 'LIDER: MANTENHA O RITMO', 'yellow'
        return 'LIDER: MANTENHA O RITMO', 'green'
    if gap is None or lateral is None:
        return 'AGUARDANDO CARRO ALVO', 'neutral'
    if gap < -cfg['car_length']:
        return 'ALVO ATRAS: DEVOLVA POSICAO', 'red'
    if gap < cfg['min_gap']:
        return 'AFASTE-SE DO CARRO ALVO', 'red'
    if abs(lateral) > cfg['lane_tolerance']:
        return ('ALINHE A DIREITA' if lateral > 0 else 'ALINHE A ESQUERDA'), 'yellow'
    if gap > cfg['max_gap']:
        return 'APROXIME-SE DO CARRO ALVO', 'yellow'
    return 'MANTENHA A FORMACAO', 'green'
