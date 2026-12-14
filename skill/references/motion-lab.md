# 代码动画实践

## 先看可动的例子

在技能根目录运行。Python 3.11+，FFmpeg 和 ffprobe 在 PATH 中。与视频链接识别环境分开安装，避免两个 OpenCV 发行包争用 cv2。下列依赖只供内置 Python 样片及动态检查，其他引擎按工程锁定。不要覆盖用户已有输出，独立目录存每个版本。

```sh
python -m pip install -r scripts/requirements-motion.txt
python scripts/moonwake_demo.py --out trial --proof
python scripts/moonwake_demo.py --out trial
python scripts/motion_audit.py trial/moonwake.mp4 trial/trace.json --stem trial/sfx.wav --out trial/audit.json
python scripts/qa_video.py trial/moonwake.mp4 --out trial/qa --width 1280 --height 720 --fps 24 --audio required --transition 10.25
python scripts/moonwake_demo.py --out later --delay 12
python -m unittest discover -s tests
```

proof.jpg 是小图预演。正式输出有 movie 文件 moonwake.mp4、环境 air.wav、动作 actions.wav、合成 sfx.wav、动作表 actions.csv 和 trace.json。首帧为 0，右端不含，整数帧率。帧 F 在采样率 S 的位置为 round(F×S/fps)。资产时间和输出时间分开。可变帧率用真实时间戳，不套算整数。切勿修改一个独立秒数让其他消费者猜测。脚本只演示一种 16:9 剧情，不是通用文生视频工具。

## 给新项目复用

以 assets/moonwake.json 为时钟范例，换成自己的事件、动作和场景。先从一张 scene-card.json 规划角色状态，给要精确对齐的事件取名字。director_clock.Clock.load 读取 beats，shift 可整体延后，interval 给当前段和相位，sample 提供声音位置。运动、镜头、音色、字幕、切镜、检查时点都从同一个时钟求值。新片重写 scene.draw 与 score.synth 或接其他渲染器，不要只改名称。样片脚本依赖特定事件顺序和几何。为每个剧情关键点写可计算的预期，例如手与杯子相距不超过约定值，或落脚到下一步前脚底相对地面保持稳定。

### 十二个动作练习

|动作|可直接试的参数或实现|失败后先改什么|
|---|---|---|
|预备|scene.draw 的 charge 在跳前 5–7 帧蓄力|先把反向预备压小，避免先跳一下|
|挤压伸展|director_clock.stretch 让两轴倍率互为倒数|先检查体积感与面部比例，不要伸缩整幅照片|
|重量|arc 的高度 H、总时长 T 对应竖向加速度 8H/T²|先调整飞行时间和落地冲击，别把重物做成漂浮|
|惯性|settle(t,3,7) 随时间衰减回稳|抖动过久增大阻尼，碰撞前不要穿插|
|跟随|follow(t,i,0.04,sample) 让第 i 段延迟响应|根部先行，锁住连接点|
|重叠|world.koi 中各根鳍条的相位有差值|按刚度减小近根部摆幅|
|弧线|首跃用 arc，二跃用形状保持插值|检查最高点、切线和速度过零位置|
|缓入缓出|ease 只用在需要停稳的段上|连续穿行不要每个路点都刹停|
|次级动作|world.ripple 从触水帧计算水滴年龄和波半径|先修接触，再修溅射，别让粒子先出现|
|节奏|shift('hit',12) 使点月、揭晓和声音一起延后|给反应留读，别平均分配镜头|
|夸张|scene.draw 在点月时放大光斑，短暂改变尺度|高光吞掉轮廓就减亮或错峰|
|姿态|剪影检查最高点、落点与转向前后|四肢重叠时换视角、错开动作或调整关键姿态|

## 实测、定位与返修

脚本只做离线筛查。trace 至少包含 movie_sha256、fps、frames、cuts 和 beats，代码片以 kind=procedural 标注。可给 contacts（event、frame、actual、target、tolerance，同坐标系），focus（逐帧 [帧号,x,y]，输出像素），boxes（frame、id、box=[左,上,右,下]），audio_events（事件名列表）。轨迹来自引擎记录，不能冒称从像素识别了肢体。漏填项按报告 coverage 标明未测。镜头变动需更新 trace 和散列。

- FAIL 先修硬错误。INSPECT 依 flags 中的帧段复看，处理意外冻结、过强光流、跳位、裁切、闪烁、抢焦和重复候选。亮度仅为注意力线索。SCREENED_ONLY 仍需看听，算法会漏检。采样差分不能证明镜头身份。声音数值来自导出混音的 5 ms 能量窗，强环境、渐起、预响和叠音需分轨复听。缺省以一帧为提示线，不把估计值当听感。
- 切镜对照预期帧。改变动作参数时确定影响区间，包含跟随、倒影、余音和转场。保留原版后在缓存副本运行 `python scripts/moonwake_demo.py --out trial --repair 235 255`，只重画 [235,255) 的图像，重算全音轨并重新编码。比对边界、复跑检查。时钟变化或全局素材、渲染逻辑变化时重渲全片。禁止沿用旧版审查记录。
- 纯程序片用 `python scripts/check_procedural.py trial/audit.json trial/viewing.json --out trial/visual-report.json`。按 assets/viewing.example.json 记录实看片段、源码散列、审片笔记、audit 散列和每个标记序号的结论。没有连看就留未验证。混合片同时检查真实外部素材的身份、时间范围、候选和许可，不能用程序报告豁免。HTML 源审计保留 check_visuals.py，其他引擎需导出可核查时间线，不能把 Python 源码当 HTML。最终沿用 quality-rubric.md 与 check_review.py，脚本通过只代表记录一致。


## 固定片长与声音联动

`python scripts/beacon_demo.py --out beacon --delay 12` 生成 12 秒的玻璃鸟练习。用 --delay 0 输出基准到另一目录。plan(12) 通过 Clock.hold('release',12,minimum_tail=24) 在犹豫段增加 12 帧，从最后的留白扣除相同时间。放光到灯塔始终 36 帧，点亮从 216 帧推迟到 228 帧。超过保护余量直接报错，改选可以压缩的段落。声音尾音和阅读时长也要单独复核。要自然延长总时长则用 shift。

给常规 audio_mix.py 输入的 JSON 顶层增加 clock 字段指向相对时间表文件，条目写 event 和可选整数 offset_frames。例如用 event=hit、offset_frames=6 对准揭晓。脚本从命名事件重新推导时长和 anchor_seconds，旧秒数不会覆盖新时钟。未标 event 的条目仍是固定秒数。保留 source_range 与 transient_offset，负偏移不得越过开头。内存中改时可调用 clock.bind(spec)，将解析后的秒数用于自己的混音器。命令行用更新后的 beats 文件，不能一边改内存时钟一边读旧文件。
