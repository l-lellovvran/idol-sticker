# idol-sticker

追星自制物料 & 偶像贴纸设计工作室 Agent Skill。

上传偶像照片即可自动抠图并生成高颜值贴纸，**100% 保留人物原貌（纯算法图像处理，不重绘人脸）**，采用「首轮直接出实图试样 → 按喜欢的风格扩量定制任意张数」的零门槛体验。

## 两大风格线

1. **复古波普大头贴（`retro-pop`）**
   - Risograph 双色调配色体系（波普强对比 / 糖果亮色 / 胶片柔和）
   - 支持半调网点（Halftone）、胶片颗粒（Film Grain）、干净纯色（Clean）三种质感
   - 支持矩形方格、三格/四格条状，以及沿轮廓平滑模切的异形贴纸
   - 首轮自动输出 **12 色实图试样 + 3 种质感对比卡**

2. **高饱和多巴胺贴纸（`dopamine`）**
   - 原彩通透提亮 + 原创两层可自由组合的高饱和 Pop / Y2K 底纹
   - 丰富漫画贴片、手绘元素、自定义潮流文字与合体荧光描边
   - 支持矩形方格与带破框几何背板的异形贴纸
   - 首轮自动输出 **9 宫格实图试样**，可按氛围色（彩虹 / 甜系 / 鲜果 / 自定义应援色）、装饰丰富度、贴片风格自由扩量

## 安装与使用

使用 `skills` CLI 一键安装：

```bash
npx skills add l-lellovvran/idol-sticker
```

或将本仓库下载/克隆到你所用 Agent 的 Skills 目录（如 `~/.agents/skills/idol-sticker`、`~/.workbuddy/skills/idol-sticker`），或在支持 `SKILL.md` 的桌面 Agent（如 WorkBuddy、豆包工作等）中直接导入整个技能文件夹。

安装完成后，直接在支持 Agent Skills 的工具中上传照片并说「做偶像贴纸」「做复古大头贴」「做多巴胺贴纸」即可触发完整两阶段交互流程。

## 运行环境与依赖

- Python 3.9+（macOS / Linux）
- 首次运行时在技能目录下执行 `bash scripts/setup_env.sh` 自动创建本地 `.venv` 虚拟环境并安装所需依赖：
  - `pillow`、`numpy`、`scipy`、`scikit-image`、`opencv-python-headless`、`rembg[cpu]`、`onnxruntime`
- 首次抠图时 `rembg` 会自动下载分割模型到本地 `~/.u2net/`，之后可完全离线运行。

## 目录结构

```text
idol-sticker/
├── SKILL.md                     # Agent Skill 主指令与交互流程
├── LICENSE                      # GNU GPL v3.0 开源许可证
├── README.md                    # 项目说明
├── palettes/
│   ├── retro_pop.json           # 复古波普双色调配色库
│   └── dopamine.json            # 高饱和多巴胺配色库
├── scripts/
│   ├── retro_pop.py             # 复古波普大头贴生成引擎 & 抠图模块
│   ├── dopamine.py              # 高饱和多巴胺贴纸生成引擎
│   ├── render_palette_card.py   # 配色色卡生成脚本
│   └── setup_env.sh             # 本地虚拟环境一键初始化脚本
└── assets/
    └── retro_palette_card.png   # 复古配色参考色卡
```

## 作者与许可

- **作者**：[l-lellovvran](https://github.com/l-lellovvran)
- **原始仓库**：https://github.com/l-lellovvran/idol-sticker
- **开源协议**：本项目基于 [GNU General Public License v3.0 (GPL-3.0)](LICENSE) 开源，可免费使用与修改；若二次分发或发布衍生版本，需保留原作者署名与原始仓库链接，并同样以 GPL-3.0 协议开源。
