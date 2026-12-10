# Kageokuri · 估计乐谱与合成工程

工程入口为 render.py。全曲 235.2 秒，44.1 kHz 立体声。从解压目录运行以下 PowerShell 命令可构建试听文件。已在 Windows x64、Python 3.11 上用单独的工程目录实测。

```powershell
uv venv .venv --python 3.11
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.venv/Scripts/python.exe render.py Kageokuri.synth.flac
```

## 乐谱和音源

bass.json、guitar.json、piano.json、other.json 保存音符和音色。start 和 duration 的单位是秒，midi 为音高，amplitude 为音符振幅，patch 选择本轨的谐波音色。渲染器从谐波系数生成振荡器波形，再用 DAWDreamer 的 SamplerProcessor 接收 MIDI 音符。pan 字段用于估计同一音色的平均声像。轨名沿用分离模型的分类。other 包含多种伴奏声部。自动扒谱可能漏掉内声部、识别出泛音或把同一音符拆成多段。

drums.json 用五个频段的瞬态拟合底鼓、鼓身、军鼓、敲击瞬态和镲片。一个真实击打可触发多个频段。合成器根据时间、音量、衰减和声像产生扫频正弦与滤波噪声。

voice.json 保存音高分段，时间单位为 10 毫秒。voice-controls.npz 保存 36 维谱包络、非周期成分、清浊音标记和相对音高弯曲。WORLD 据此合成单声道人声。谱包络保留原演唱的发音轮廓，时间编辑仍受这些逐帧参数约束。工程没有歌词、音素谱或可辨认的原唱音源。

mix.json 保存六轨的推子、左右声道 200 毫秒间隔的增益自动化、均衡曲线和声场参数。DAWDreamer 完成各轨汇总。render.py --raw-stems 目录 可同时写出混音前的合成轨。

## 验证与导出

比较文件 comparison.json 记录全曲与原始母带的客观差异。运行 compare.py 原曲.flac 合成曲.flac 可重新测量，需额外安装 librosa==0.11.0。节奏指标比较 20 毫秒步长的起音强度，音高指标比较每帧的十二音级分布。两者均衡量整体特征，不能当作音符识别正确率。采样域信噪比也受合成器相位影响。

edit-test.json 记录单音编辑实验。把 157.0103 秒的贝斯音从 MIDI 37 升到 39，渲染差异延续到约 157.625 秒，包含释放尾音。

Kageokuri.mid 可直接导入钢琴卷帘。其时间轴以固定 120 BPM 换算以保留实际秒数，未推断小节和拍号。JSON 是构建入口，MIDI 是乐谱导出。调整 JSON 后可安装 pretty-midi==0.2.11.post0 并执行 export_midi.py 更新 MIDI。
