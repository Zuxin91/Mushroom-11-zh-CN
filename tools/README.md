# 开发与重建说明

玩家只需要发布 ZIP 里的 `一键安装汉化.bat` 或 `直接复制到游戏目录/`；本目录的 Python 脚本用于重新构建、验证与打包。

## 依赖

```powershell
pip install -r tools\requirements.txt
```

- Python 3.10+（实测 3.12）。
- 运行 `tools/bin/PatchMushroom11.exe` 需要 Windows 自带的 .NET Framework 4.x；Linux/macOS 可用 Mono 运行该 .NET Framework 可执行文件，或用 csc 重新编译。
- 资源处理依赖 UnityPy 1.26.3；它会安装 Pillow、lz4、brotli、text2ddecoder 等传递依赖。

## 构建输入

从正版 Steam 游戏取得未经修改的四个文件，按以下结构放入 `.build/original/`（该目录被 Git 忽略）：

```text
.build/original/Mushroom_11_Data/resources.assets
.build/original/Mushroom_11_Data/sharedassets0.assets
.build/original/Mushroom_11_Data/sharedassets2.assets
.build/original/Mushroom_11_Data/Managed/Assembly-CSharp.dll
```

如果已经用本项目的安装器打过补丁，原文件会保存在 `<游戏目录>\.m11-zh\backup\`，可直接复制。

脚本硬编码了原版四个文件的 SHA-256：

| 文件 | 原始 SHA-256 |
| --- | --- |
| `resources.assets` | `1e14d18eb0c042e1ebd103abe3a81b58aab7e038cdb474b41580a756806e36f0` |
| `sharedassets0.assets` | `e884acd484f3284611434b62e5e9c40b74a9f1cc312b1bcea0d9a38f5b9cf78e` |
| `sharedassets2.assets` | `35445fa150921656f3179ce33b0048841d41cd361f48abee91ab07b70c4becce` |
| `Managed/Assembly-CSharp.dll` | `8976bdea22cb5e2cdb9f44b8c606e7d64aad44fd04deb906668e8a09abfe031d` |

## 构建流程

```powershell
python tools\build_assets.py --original-dir .build\original --out-dir 直接复制到游戏目录
python tools\build_assembly.py --original-dir .build\original --out-dir 直接复制到游戏目录
python tools\verify_patch.py --original-dir .build\original
python tools\make_release.py
```

默认参数已指向 `.build\original` 与 `直接复制到游戏目录`，所以安装好依赖并准备原文件后直接运行脚本即可。

### build_assets.py

1. 读取并校验三个原始资源文件。
2. 读取 `translations/en-US.json` 与 `zh-CN.json`，检查 102 个键、占位符、富文本标签与重要换行。
3. 把中文 JSON 生成 `<Locale>` XML，替换 `resources.assets` 中路径 ID 37 的 `Locale-fr` TextAsset，其他对象不动。
4. 主界面字体 `sharedassets0.assets` 路径 ID 427：
   - 解析旧 `TextMeshProFont` 的 148 条字形记录。
   - 旧字形的 `y` 在 518–1018，图集却是 1024×512 且 WrapMode=Repeat；统一减 512 后放入新图集。
   - 增加译文与 `简体中文` 标签涉及的 166 个非 ASCII 字形（`É` 已存在），总数 314。
   - 图集扩为 2048×1024，材料 `_TextureWidth/_TextureHeight` 同步。
5. 制作人员字体 `sharedassets2.assets`：
   - 路径 98 `GrizzlyBear5Solid All Accents Sub SDF`，原记录 148 条、其中两条是完全相同的空格，解码为 147 个唯一字形后按字典去重；补 166 个非 ASCII 字形（`É` 已存在），新图集 1024×1024（46 px 栅格、斜率 21）。
   - 路径 99 `ARIAL SDF`，原 98 个字形，补 167 个非 ASCII 字形（含仅由 Noto Sans SC 子集提供的 `É`），新图集 1024×1024（60 px 栅格、斜率 19）。
   - 两个纹理路径 44/29，材质路径 28/26 一并修改。

`assets/fonts/ZCOOLKuaiLe-Regular.ttf` 覆盖所有中文及中文标点；`NotoSansSC-Bold-fallback.ttf` 仅用于 `ARIAL SDF` 缺少的 `É`。如果译文扩展到更多 ZCOOL KuaiLe 没有的字符，需要重新生成 fallback 子集或换用覆盖更广的中文字体。

### SDF 参数

- Alpha8 约定：255 为字形内部，128 为边界，0 为远离字形；原图集相邻像素的 alpha 梯度中位数即脚本中的 `slope`。
- 渲染：`ImageFont.truetype(..., render_px)` + `getbbox(anchor="ls")` 取得紧贴字形的矩形；随后在带边距的画布上绘制，再做 `distance_transform_edt`。
- 量化：`alpha = clip(127.5 + (inside_distance - outside_distance) * slope, 0, 255)`。
- 排版：只新增字形条目；`xOffset` 为左边界相对基线的偏移，`yOffset` 为顶边相对基线的偏移，`xAdvance` 来自 FreeType 的 `getlength`。Latin 原字形、字距 kerning 与 FaceInfo 的 PointSize/Ascender/Descender 不改。

### build_assembly.py 与 PatchMushroom11.cs

`PatchMushroom11.exe` 接收原版和输出路径，使用 dnlib 修改 `CMushroomManager`：

```csharp
// Awake() 开头，g = this 之后：
m_languages = new[] { "ENGLISH", "简体中文" };
m_languageCodes = new[] { "en", "fr" };

// 在读取 LANG 偏好前：
m_defaultLang = "fr";

// languageCodeFromSteam(string) 入口：
if (arg == "schinese" || arg == "tchinese") return "fr";
```

中文实际存放在资源键 `config/locale-fr` 的 TextAsset 中，因此代码继续使用内部语言代码 `fr`。这样不需要修改 `mainData` 或任何关卡场景中的序列化语言数组。`CGui` 的字体、`languageClick`/`languagePick` 循环均按原版代码工作。

原版 `Awake()` 的 IL 栈深上限异常地是 43，dnlib 会重算；注入后最大栈深为 5，足够容纳 `newarr/dup/stelem.ref`。`languageCodeFromSteam()` 新前缀最大栈深 3。`verify_patch.py` 会检查这些关键 ldstr 与最大栈深。

重新编译补丁器：

```powershell
C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /codepage:65001 /target:exe /out:tools\bin\PatchMushroom11.exe /reference:tools\bin\dnlib.dll tools\PatchMushroom11.cs
```

`dnlib.dll` 为 dnlib 2.1（MIT），许可在 [../licenses/dnlib.LICENSE.txt](../licenses/dnlib.LICENSE.txt)。

## 验证

```powershell
python tools\verify_patch.py --original-dir .build\original
```

检查项：

- `manifest.json` 中四个文件的大小与 SHA-256。
- 翻译键数、占位符与换行是否保持。
- `resources.assets`：内嵌 `Locale-fr` XML 是否与 `zh-CN.json` 完全一致；英文 `Locale` 不变。
- `sharedassets0.assets`：主字体 314 个字形、2048×1024 Alpha8 图集、材质尺寸、全部所需字符；有原文件时逐字形核对旧字形是否保留且 y 已规范。
- `sharedassets2.assets`：两个字体全部所需字符、图集/材质尺寸；有原文件时确认只改动 6 个预期对象。
- `Assembly-CSharp.dll`：可被 dnfile/dncil 解析、CLR 版本、元数据行数、关键注入字符串与 maxstack。

实机回归建议至少检查：主菜单、选项 → 其他 → 语言显示、制作人员名单的顶部角色标题与底部滚动角色标题、中英文切换后重启是否保留选择。

## 发布

```powershell
python tools\make_release.py
```

会生成：

- 根目录 `manifest.json`（四个文件的大小与 SHA-256）。
- `dist/Mushroom-11-zh-CN-v1.0.0/`：面向玩家的展开目录。
- `dist/Mushroom-11-zh-CN-v1.0.0.zip`：发布 ZIP。
- `dist/SHA256SUMS.txt`：ZIP 的 SHA-256。

`dist/` 被 Git 忽略，需要时由脚本重新生成。发布 ZIP 不包含原始游戏文件、`.build`、`.work` 或备份，只含补丁载荷、安装/还原脚本、说明、许可和 Manifest。

## 安装器

- `install.ps1` 先确认游戏目录含 `Mushroom_11.exe`，校验每个补丁文件 SHA-256；备份原文件到 `.m11-zh\backup`（已存在则不覆盖）；若目标文件已经等于补丁而备份不存在则拒绝继续，避免把补丁误备份为原版。
- `uninstall.ps1` 从备份恢复，并核对四个原版 SHA-256；缺备份时提示使用 Steam 验证。备份目录保留。
- 两个 `.bat` 把可选的第一个参数作为 `-GameDirectory` 传入，因此支持把游戏文件夹拖到 `.bat` 上。
