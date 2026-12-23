"""SpaceMouse evdev input and virtual Linux gamepad / keyboard."""
from pathlib import Path
from evdev import UInput, AbsInfo, ecodes as e

AXES = ['Off', 'Left X', 'Left Y', 'Right X', 'Right Y', 'LT', 'RT']
PAD = dict(zip(['A', 'B', 'X', 'Y', 'LB', 'RB', 'Back', 'Start', 'Guide',
                'L3', 'R3', 'Up', 'Down', 'Left', 'Right'],
               [304,305,307,308,310,311,314,315,316,317,318,544,545,546,547]))
KEYS = {k[4:]: v for k,v in vars(e).items()
        if k.startswith('KEY_') and 0 < v <= 248}
ACTIONS = {'Off': None, **{'Pad '+k:(0,v) for k,v in PAD.items()},
           **{'Key '+k:(1,v) for k,v in sorted(KEYS.items())}}
CODES = [e.ABS_X,e.ABS_Y,e.ABS_RX,e.ABS_RY,e.ABS_Z,e.ABS_RZ]


def preset(wasd=False):
    rows = [['Off', False, 12, 1.0, 1.0, 35, 'Off', 'Off'] for _ in range(6)]
    if wasd:
        rows[0][-2:] = ['Key A','Key D']
        rows[1][-2:] = ['Key W','Key S']
    else:
        rows[0][0], rows[1][0] = AXES[1:3]
    return [rows, ['Key SPACE','Key LEFTSHIFT'] if wasd else ['Pad A','Pad B']]


def devices():
    for p in Path('/sys/class/input').glob('event*/device'):
        try:
            vendor = (p/'id/vendor').read_text().strip()
            product = (p/'id/product').read_text().strip()
            name = (p/'name').read_text().strip()
            if vendor in ('256f','046d') and ('spacemouse' in name.lower()
                    or product in ('c62e','c62f','c658','c652')):
                if int((p/'capabilities/abs').read_text().split()[-1],16) & 63 == 63:
                    yield '/dev/input/'+p.parent.name, name
        except OSError:
            continue


class Mapping:
    def __init__(self, config):
        self.rows, self.buttons = config
        self.held = [0]*6
        used = set()
        for axis, inv, dead, gain, curve, press, low, high in self.rows:
            if not (0 <= dead <= 95 and .1 <= gain <= 10 and
                    .1 <= curve <= 5 and 1 <= press <= 100):
                raise ValueError('Check dead zone, gain, curve and press ranges')
            if axis != 'Off' and axis in used:
                raise ValueError('Assign each analog destination only once')
            used.add(axis)
        bindings = self.buttons + [k for r in self.rows for k in r[-2:]]
        self.actions = {ACTIONS[k] for k in bindings} - {None}
        self.pad = bool(used - {'Off'}) or any(d == 0 for d,k in self.actions)
        if not self.pad and not self.actions:
            raise ValueError('Choose at least one output')

    def frame(self, raw, buttons):
        analog = [0]*6
        active = set()
        for i,(axis, inv, dead, gain, curve, press, low, high) in enumerate(self.rows):
            v = raw[i] * (-1 if inv else 1)
            amount = min(1., max(0., (abs(v)*100-dead)/(100-dead))**curve * gain)
            sign = 1 if v >= 0 else -1
            if axis != 'Off':
                j = AXES.index(axis)-1
                analog[j] = round(amount * sign * 32767) if j<4 else round(amount*255) if sign>0 else 0
            threshold = press * (.75 if self.held[i] == sign else 1)
            self.held[i] = sign if amount*100 >= threshold else 0
            if self.held[i]:
                active.add(ACTIONS[high if sign>0 else low])
        active.update(ACTIONS[k] for k,b in zip(self.buttons,buttons) if b)
        return analog, active - {None}


class Output:
    def __init__(self, mapping):
        self.nodes = {}
        self.last = {}
        try:
            if mapping.pad:
                axes = [(code, AbsInfo(0,-32767,32767,0,0,0) if i<4 else
                         AbsInfo(0,0,255,0,0,0)) for i,code in enumerate(CODES)]
                self.nodes[0] = UInput({e.EV_ABS:axes,e.EV_KEY:list(PAD.values())},
                                       name='SpacePad Gamepad', product=0x6001)
            keys = {k for d,k in mapping.actions if d}
            if keys:
                # Include a letter row so desktop stacks classify this as a keyboard.
                self.nodes[1] = UInput({e.EV_KEY:sorted(keys | set(range(16,26)))},
                                       name='SpacePad Keyboard', product=0x6002)
        except Exception:
            self.close()
            raise

    def send(self, analog, active):
        state = {(d,e.EV_KEY,k):1 for d,k in active}
        if 0 in self.nodes:
            state.update({(0,e.EV_ABS,k):v for k,v in zip(CODES,analog) if v})
        dirty = set()
        for key in self.last.keys() | state.keys():
            d,t,k = key
            if self.last.get(key,0) != state.get(key,0):
                self.nodes[d].write(t,k,state.get(key,0))
                dirty.add(d)
        for d in dirty:
            self.nodes[d].syn()
        self.last = state

    def close(self):
        try:
            self.send([0]*6,set())
        finally:
            for node in self.nodes.values():
                node.close()
            self.nodes.clear()
