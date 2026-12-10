from pathlib import Path
import json
import argparse
import numpy as np
import soundfile as sf
from scipy.signal import firwin2, minimum_phase, oaconvolve, butter, sosfilt, resample_poly
import dawdreamer as daw
import pyworld as world

ROOT = Path(__file__).resolve().parent
RATE = 44100
FRAMES = 10372320
TRACKS = ["bass","guitar","piano","other","drums","voice"]

def score(name):
    return json.loads((ROOT/(name+".json")).read_text())

def pitched(name):
    data = score(name)
    engine = daw.RenderEngine(RATE, 256)
    graph = []
    names = []
    for number, patch in enumerate(data["patches"]):
        notes = [n for n in data["notes"] if n["patch"] == number]
        if not notes:
            continue
        label = f"{name}_{number}"
        # An analytic harmonic oscillator bank supplies the sampler's source.
        # Place the root near the highest note so the upper partials stay band-limited.
        root = max(n["midi"] for n in notes)
        freq = 440 * 2**((root-69)/12)
        t = np.arange(int(RATE*(max(n["duration"] for n in notes)+1.0)))/RATE
        wave = np.zeros_like(t)
        for h, amp in enumerate(patch["harmonics"],1):
            if h*freq < .47*RATE:
                wave += amp*np.sin(2*np.pi*h*freq*t + .3*h*(h-1))
        level = max(n["amplitude"] for n in notes)
        mean_pan = np.average([n["pan"] for n in notes],weights=[n["amplitude"] for n in notes])
        stereo = np.stack([wave*(1-mean_pan),wave*(1+mean_pan)])*level
        proc = engine.make_sampler_processor(label,stereo.astype("float32"))
        for param,value in [(0,root),(1,1),(2,1000*patch["attack"]),
                            (3,1000*patch["decay"]),(4,patch["sustain"]),(5,1000*patch["release"])]:
            proc.set_parameter(param,float(value))
        for n in notes:
            velocity = int(np.clip(round(127*n["amplitude"]/level),1,127))
            proc.add_midi_note(n["midi"],velocity,n["start"],n["duration"])
        graph.append((proc,[]))
        names.append(label)
    bus = engine.make_add_processor("bus",[1.]*len(names))
    engine.load_graph(graph+[(bus,names)])
    engine.render(FRAMES/RATE)
    return engine.get_audio().T.copy()

def percussion():
    data = score("drums")
    rng = np.random.default_rng(91)
    out = np.zeros((FRAMES,2),"f")
    filters = [butter(3,p["band"],fs=RATE,btype="band",output="sos") for p in data["patches"]]
    for hit in data["hits"]:
        k = hit["patch"]
        decay = hit["decay"]
        index = round(hit["start"]*RATE)
        length = min(FRAMES-index,round(RATE*decay*4))
        if length <= 0:
            continue
        t = np.arange(length)/RATE
        noise = sosfilt(filters[k],rng.normal(size=length))
        wave = noise / max(1e-8,np.sqrt(np.mean(noise**2)))
        if k == 0:
            wave = 1.4*np.sin(2*np.pi*(52*t+78*.036*(1-np.exp(-t/.036))))+.14*wave
        if k == 1:
            wave = .75*wave+.85*np.sin(2*np.pi*(169*t+18*.02*(1-np.exp(-t/.02))))
        wave *= np.exp(-t/decay)*np.minimum(1,t/.001)*hit["amplitude"]
        pan = hit["pan"]
        out[index:index+length] += wave[:,None]*np.array([1-pan,1+pan])
    return out

def vocal():
    data = score("voice")
    controls = np.load(ROOT/"voice-controls.npz",allow_pickle=False)
    f0 = np.zeros(len(controls["bend"]))
    for note in data["notes"]:
        sl = slice(note["start"],note["start"]+note["frames"])
        f0[sl] = 440*2**((note["midi"]+controls["bend"][sl]-69)/12)
    f0 *= controls["voiced"]
    args = data["sample_rate"],data["fft_size"]
    sp = world.decode_spectral_envelope(controls["cepstrum"].astype(float),*args)
    ap = world.decode_aperiodicity(controls["aperiodicity"].astype(float),*args)
    mono = world.synthesize(f0,sp,ap,args[0],data["frame_ms"])
    mono = resample_poly(mono,147,80)[:FRAMES].astype("float32")
    return np.column_stack([mono,mono])

def mixdown(stems, destination):
    cfg = score("mix")
    engine = daw.RenderEngine(RATE,256)
    graph = []
    for name,audio in stems.items():
        settings = cfg[name]
        if "eq_hz" in settings:
            fir = minimum_phase(firwin2(1025,settings["eq_hz"],np.square(settings["eq_gain"]),fs=RATE))
            audio = oaconvolve(audio,fir[:,None],axes=0)[:len(audio)].astype("float32")
        times = np.arange(len(audio))/RATE
        for ch in range(2):
            gain = np.interp(times,settings["time"],settings["gain"][ch])
            audio[:,ch] *= gain
        delay = settings["side_delay_samples"]
        if delay:
            mid = audio.mean(axis=1)
            side = np.zeros_like(mid)
            side[delay:] = mid[:-delay]*settings["side_level"]
            audio[:,0] += side
            audio[:,1] -= side
        graph.append((engine.make_playback_processor(name,audio.T.copy()),[]))
    bus = engine.make_add_processor("master",[cfg[n]["fader"] for n in stems])
    engine.load_graph(graph+[(bus,list(stems))])
    engine.render(FRAMES/RATE)
    mix = engine.get_audio().T
    # Smooth peak limiting only above the threshold.
    threshold = .86
    mix = np.sign(mix)*(np.minimum(abs(mix),threshold)+(1-threshold)*np.tanh(np.maximum(0,abs(mix)-threshold)/(1-threshold)))
    sf.write(destination,mix,RATE,subtype="PCM_16")

def generate(name):
    if name=="drums":
        return percussion()
    if name=="voice":
        return vocal()
    return pitched(name)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("destination",type=Path,nargs="?",default=Path("Kageokuri.synth.flac"))
    parser.add_argument("--raw-stems",type=Path,help="Write synthesized pre-mix stems")
    args=parser.parse_args()
    stems={}
    for name in TRACKS:
        print("Synthesizing",name,flush=True)
        stems[name]=generate(name)
        if args.raw_stems:
            args.raw_stems.mkdir(exist_ok=True,parents=True)
            sf.write(args.raw_stems/(name+".wav"),stems[name],RATE,subtype="FLOAT")
    mixdown(stems,args.destination)

