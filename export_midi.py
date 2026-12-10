from pathlib import Path
import json
import numpy as np
import pretty_midi
ROOT=Path(__file__).resolve().parent
def load(n):
    return json.loads((ROOT/(n+".json")).read_text())
def export(path):
    song=pretty_midi.PrettyMIDI(resolution=960,initial_tempo=120)
    programs={"bass":33,"guitar":27,"piano":0,"other":81,"voice":53,"drums":0}
    for name,program in programs.items():
        inst=pretty_midi.Instrument(program,is_drum=name=="drums",name=name)
        data=load(name)
        if name=="drums":
            for n in data["hits"]:
                start=n["start"]
                velocity=int(np.clip(127*np.sqrt(n["amplitude"]),1,127))
                pitch=data["patches"][n["patch"]]["midi"]
                inst.notes.append(pretty_midi.Note(velocity,pitch,start,start+min(.1,n["decay"])))
        elif name=="voice":
            for n in data["notes"]:
                start=n["start"]*.01
                inst.notes.append(pretty_midi.Note(75,n["midi"],start,start+n["frames"]*.01))
        else:
            for n in data["notes"]:
                start=n["start"]
                vel=int(np.clip(127*np.sqrt(n["amplitude"]),1,127))
                inst.notes.append(pretty_midi.Note(vel,n["midi"],start,start+n["duration"]))
        song.instruments.append(inst)
    song.write(str(path))
if __name__=="__main__":
    export(ROOT/"Kageokuri.mid")
