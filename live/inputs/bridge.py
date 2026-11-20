import argparse
import json
import math
import struct
import sys
import signal
import subprocess
from contextlib import contextmanager
from controls import MidiText, pcm_level
from sink import Sink

def parse_args():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--midi', type=str, metavar='PATH')
    group.add_argument('--audio', type=str, metavar='DEVICE')
    group.add_argument('--gpio', type=int, metavar='int')
    group.add_argument('--stdin', action='store_true')
    parser.add_argument('--gain', type=float, default=3.0)
    parser.add_argument('--text', type=str, default='GO', dest='text')
    parser.add_argument('--endpoint', type=str, default='http://127.0.0.1:8090/api/control')
    parser.add_argument('--dry-run', action='store_true', dest='dry_run')
    args = parser.parse_args()
    if not math.isfinite(args.gain) or args.gain <= 0:
        parser.error("--gain must be positive finite")
    if len(args.text) > 64:
        parser.error("--text must be <=64")
    return args

@contextmanager
def gpio_handler(pin, args):
    from gpiozero import Button
    btn = Button(pin, pull_up=True, bounce_time=0.05)
    try:
        yield btn
    finally:
        btn.close()

def run_midi(args):
    midi_text = MidiText(args.text)
    parser = midi_text
    with open(args.midi, 'rb', buffering=0) as f:
        while True:
            chunk = f.read(4096)
            if not chunk:
                break
            partial = parser.feed(chunk)
            if partial:
                sink.push(partial)

def run_audio(args):
    cmd = ['arecord', '-q', '-D', args.audio, '-r', '16000', '-t', 'raw', '-f', 'S16_LE', '-c', '1']
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=None)
    try:
        while True:
            raw = proc.stdout.read(3200)
            if not raw:
                if proc.poll() is None:
                    proc.wait()
                if proc.returncode != 0:
                    raise RuntimeError
                break
            samples = list(struct.iter_unpack('<h', raw))
            flat = [s[0] for s in samples]
            partial = pcm_level(flat, args.gain)
            sink.push(partial)
    finally:
        proc.stdout.close()
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()

def run_gpio(args):
    with gpio_handler(args.gpio, args) as btn:
        while True:
            btn.wait_for_press()
            sink.push({"text": args.text})
            btn.wait_for_release()

def run_stdin(args):
    midi_text = MidiText(args.text)
    parser = midi_text
    for line in sys.stdin:
        data = json.loads(line)
        if 'midi' in data:
            chunk = bytes(data['midi'])
            partial = parser.feed(chunk)
            if partial:
                sink.push(partial)
        elif 'gpio' in data and data['gpio']:
            sink.push({"text": args.text})
        elif 'pcm' in data:
            partial = pcm_level(data['pcm'], args.gain)
            sink.push(partial)

def signal_handler(sig, frame):
    sys.exit(0)

args = parse_args()
sink = Sink(args.endpoint, args.dry_run)
signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

try:
    if args.midi:
        run_midi(args)
    elif args.audio:
        run_audio(args)
    elif args.gpio is not None:
        run_gpio(args)
    elif args.stdin:
        run_stdin(args)
finally:
    sink.close()
