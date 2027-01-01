# Mushroom 11 简体中文汉化

**非官方社区项目 · v1.0.0**  
为 Untame 的解谜平台游戏《Mushroom 11》（Steam Windows 版，游戏版本 **v1.07 B4**，Unity **4.6.9f1**）制作的简体中文界面、选项、提示与制作人员名单汉化。

> 本项目与 Untame、Valve 或 Steam 没有隶属关系，也未获得官方认可。游戏本体与原始素材版权归其权利人所有，请先拥有正版游戏。

> **玩家安装：** 解压发布 ZIP 后双击 `一键安装汉化.bat`，或把 [直接复制到游戏目录](直接复制到游戏目录/) 里的全部内容复制到游戏安装目录并覆盖。详细步骤与还原方式见 [docs/使用说明.md](docs/使用说明.md)。

## 这个项目做了什么

| 模块 | 结果 |
| --- | --- |
| 本地化文本表 | 替换 `resources.assets` 中 `Locale-fr` 的 102 条文本，其中 78 条可见文本已翻译；其余 24 条为人名、工作室、品牌、占位符、空白串或 `INFO_*` 内部条目，保持原样 |
| 主界面字体 | 给游戏实际使用的 `GrizzlyBear5Solid SDF`（`sharedassets0.assets`，路径 ID 427）补充 **166** 个字形，总数 **148 → 314**；Alpha8 SDF 图集 **1024×512 → 2048×1024** |
| 制作人员字体 | 给名单专用的 `GrizzlyBear5Solid All Accents Sub SDF`（147 → 313 字形）与 `ARIAL SDF`（98 → 265 字形）补充同一套中文字形；两张图集均由 **512×512 → 1024×1024** |
| 语言选项 | 用 dnlib 向 `CMushroomManager` 注入少量 IL：安装 `ENGLISH` / `简体中文` 两项语言选择，默认简体中文；保留 `LANG=en` 偏好；把 Steam 的 `schinese` / `tchinese` 映射到中文槽位 |
| 中文渲染 | 以 **ZCOOL KuaiLe Regular** 栅格化汉字并生成与原始字体相同梯度的 SDF 距离场；人名中的 `É` 由 Noto Sans SC Bold 的 `É` 子集补齐 |
| 安装与还原 | 四文件载荷、SHA-256 校验、首次安装自动备份到 `.m11-zh/backup/`，一键还原英文并核对原始哈希 |
| 可维护性 | 翻译、字体、SDF 生成、IL 补丁源码、验证脚本和发布打包脚本全部入库，可从正版原文件重建 |

完整变更见 [CHANGELOG.md](CHANGELOG.md)，版权与第三方许可见 [NOTICE.md](NOTICE.md)。

## 实机验证

已在 **Windows + Steam 版 Mushroom 11 v1.07 B4** 上实机确认：

- 主菜单的“开始游戏 / 继续 / 章节 / 选项 / 退出”等中文正常渲染，没有 `XX` 或方框。
- “选项 → 其他 → 语言”完整显示 **简体中文**；“其他 / 语言 / 显示计时器 / 追踪统计 / 重置游戏”等选项文本正常。
- 制作人员名单中此前显示红色 `XX` 的角色标题（设计、程序、故事等）已正常显示中文；人名仍保留原文。

开发过程中实际踩到并已修复的三个字体问题是：

1. `resources.assets` 里的四套字体并不是主菜单引用的运行时字体；真正的是 `sharedassets0.assets` 的 `GrizzlyBear5Solid SDF`。
2. 只替换 `Locale-fr` 不够，注入到程序集的语言标签“简体中文”还需要额外补充“简、文”两个字形。
3. 滚动制作人员名单使用了 `sharedassets2.assets` 中的独立字体，必须一并扩充，否则角色标题会退化成 `XX`。

## 安装 / 还原

### 一键安装（推荐）

1. 完全退出游戏。
2. 双击 `一键安装汉化.bat`；如果游戏在非默认 Steam 库，把游戏文件夹（含 `Mushroom_11.exe`）拖到该 `.bat` 上。
3. 安装器会定位游戏、校验 `manifest.json` 中四个补丁文件的 SHA-256、把原文件备份到 `.m11-zh\backup\`，然后写入补丁。
4. 从 Steam 启动游戏。首次启动默认是简体中文。

也可以使用 PowerShell：

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\install.ps1 -GameDirectory "C:\Program Files (x86)\Steam\steamapps\common\Mushroom 11"
```

### 手动覆盖

把 [直接复制到游戏目录](直接复制到游戏目录/) 里的内容按原目录结构覆盖到游戏目录。手动方式不创建备份；要恢复英文版请用 Steam“验证游戏文件的完整性”。

### 还原英文

双击 `一键还原英文.bat`，或执行：

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\uninstall.ps1 -GameDirectory "C:\Program Files (x86)\Steam\steamapps\common\Mushroom 11"
```

还原后 `.m11-zh\backup` 会保留，方便再次安装。Steam“验证游戏文件完整性”同样可以恢复原版，但会覆盖补丁，需要重新安装。

## 补丁文件

补丁载荷位于 [直接复制到游戏目录](直接复制到游戏目录/)，由 [manifest.json](manifest.json) 记录大小与 SHA-256。

| 相对游戏目录的路径 | 大小（字节） | SHA-256 | 作用 |
| --- | ---: | --- | --- |
| `Mushroom_11_Data/Managed/Assembly-CSharp.dll` | 872,448 | `1a2f3ca4d6f3277a0038c6cf998809d11a72f6a5924d96f7870a1accbbd514e6` | 注入语言选项、默认中文与 Steam 中文语言映射 |
| `Mushroom_11_Data/resources.assets` | 2,506,944 | `bfc0775ab593848383635d9636dd59b783ac8ea3d914798bafcd3c46936552e1` | 将 `Locale-fr` 槽位替换为简体中文文本表 |
| `Mushroom_11_Data/sharedassets0.assets` | 4,340,312 | `b75a4c69d60d1826b40e6ad5062bcff727b0dd37ee42836a10b0d92db6b855d4` | 主界面字体补齐 166 个中文字形并扩容 SDF 图集 |
| `Mushroom_11_Data/sharedassets2.assets` | 74,856,416 | `aa3fdece4f5a17c39ee985b9f496d272c0f7e3982d7070ee9631b72d3f53f828` | 制作人员名单的两款专用字体补齐中文字形 |

`sharedassets2.assets` 本身较大（约 71.4 MiB），因为它原本就包含大量场景资源；它低于 GitHub 单文件 100 MB 限制，因此直接以普通 Git 对象提交，不依赖 Git LFS。仓库只包含修改后的四个补丁文件，不包含 `Mushroom_11.exe`、未修改的原始资源或安装备份。

## 仓库结构

```text
.
├─ README.md / CHANGELOG.md / NOTICE.md / LICENSE
├─ manifest.json
├─ 一键安装汉化.bat / 一键还原英文.bat
├─ 直接复制到游戏目录/                 # 四个可覆盖的补丁文件
│  └─ Mushroom_11_Data/
│     ├─ resources.assets
│     ├─ sharedassets0.assets
│     ├─ sharedassets2.assets
│     └─ Managed/Assembly-CSharp.dll
├─ translations/
│  ├─ zh-CN.json                     # 102 条完整中文文本表，可直接编辑
│  └─ en-US.json                     # 原版英文对照与占位符校验基准
├─ assets/fonts/
│  ├─ ZCOOLKuaiLe-Regular.ttf        # 中文 SDF 字形来源
│  ├─ OFL.txt
│  ├─ NotoSansSC-Bold-fallback.ttf   # 仅含 É 的 3 KB 子集
│  └─ OFL-NotoSansSC.txt
├─ tools/
│  ├─ build_assets.py                # 生成 Locale 与三套 TMP SDF 字体
│  ├─ build_assembly.py              # 从原版 DLL 生成语言补丁
│  ├─ PatchMushroom11.cs             # dnlib IL 补丁源码
│  ├─ bin/PatchMushroom11.exe        # 预编译补丁器
│  ├─ bin/dnlib.dll                  # dnlib 2.1（MIT）
│  ├─ verify_patch.py                # 离线静态回归检查
│  ├─ install.ps1 / uninstall.ps1    # 带备份、哈希校验的安装/还原
│  ├─ make_release.py                # 生成 manifest 与发布 ZIP
│  ├─ requirements.txt
│  └─ README.md
├─ licenses/dnlib.LICENSE.txt
└─ docs/使用说明.md                   # 玩家指南（发布 ZIP 的 README）
```

`.gitignore` 会忽略仓库根目录下误放的 `Mushroom_11.exe`、`Mushroom_11_Data/`、`.m11-zh/`、`.build/` 与 `dist/`，但不会忽略 `直接复制到游戏目录/` 里的补丁文件。

## 实现细节

### 为什么可以替换 `Locale-fr`

原版 `CLocale.loadLocaleData(string lang)` 的逻辑是：`en` 读取 `Config/Locale`，其他语言读取 `Config/Locale-<lang>`。原版虽然保留了法语文本资源 `Locale-fr`，但实际场景序列化的语言数组只有 `ENGLISH` 一项，法语并未开放。本补丁把真实的法语槽位用作中文槽位：

- 程序集在 `CMushroomManager.Awake()` 开头写入两元素数组：`m_languages = {"ENGLISH", "简体中文"}`、`m_languageCodes = {"en", "fr"}`。
- 在读取 `LANG` 偏好之前把默认值设为 `fr`，所以首次启动（没有 `LANG` 偏好）默认中文；用户切到 English 后会保存 `LANG=en`，下次仍然生效。
- `languageCodeFromSteam()` 开头新增分支：Steam 返回 `schinese` 或 `tchinese` 时直接返回 `fr`。
- 这样不需要改动九个巨大的关卡场景文件，也不需要改 `mainData` 的资源映射；`resources.assets` 中原有的 `config/locale-fr` 路径继续有效。

### 旧版 TMP SDF 字体与坐标修正

游戏使用 2014 年版本的 TextMeshPro，字体资源是自定义的 `TextMeshProFont` MonoBehaviour：

- 每个字形记录包含 `id, x, y, width, height, xOffset, yOffset, xAdvance`，SDF 图集是 `Alpha8`，边缘约 128，内部趋近 255。
- `GrizzlyBear5Solid SDF`（路径 427）原本是 1024×512、Repeat 环绕；148 个字形记录的 `y` 却在 518–1018，运行时靠纹理 Repeat 环绕到 `y-512`。本补丁把原字形规范到实际图集坐标 `y-512`，再把图集扩展到 2048×1024，原有像素区域保持不变。
- 新中文字形使用 FreeType（Pillow）以 80 px 栅格化、通过欧氏距离变换生成带符号距离场，按原图集实测的每像素约 21 级 alpha 斜率量化，再按高度优先的 shelf 算法排入图集空闲区。
- 制作人员名单的两款字体同为 Alpha8 SDF：`GrizzlyBear5Solid All Accents Sub SDF` 以 46 px、斜率 21 生成；`ARIAL SDF` 以 60 px、斜率 19 生成。`ARIAL SDF` 缺少 `É`，由 Noto Sans SC Bold 子集补齐。
- 每次修改字体都会同步更新 `FaceInfo.AtlasWidth/AtlasHeight`、材质 `_TextureWidth/_TextureHeight` 与 `Texture2D` 的实际尺寸和像素数据。

### 程序集补丁

[tools/PatchMushroom11.cs](tools/PatchMushroom11.cs) 使用 dnlib 2.1 只改两个方法：

- `CMushroomManager.Awake()`：在 `g = this` 之后写入语言标签/代码数组，在 `LANG` 偏好查询前设置默认 `fr`。
- `CMushroomManager.languageCodeFromSteam()`：在方法入口加入对 `schinese` / `tchinese` 的判断。

补丁器支持全部 392 个类型、3573 个方法的原程序集，不依赖去混淆，因为本作程序集未混淆。修改后元数据仍为 CLR v2.0.50727；dnlib 会合并部分重复 MemberRef，因此文件体积略小于原版，这是正常的元数据规范化。

## 翻译维护

- 所有可见文本在 [translations/zh-CN.json](translations/zh-CN.json)，键名与游戏一致。改完直接运行构建脚本即可重新生成资源。
- 构建时会检查 102 个键是否一一对应，并验证 `{0}`、`{11}` 等占位符与 `&lt;size=…&gt;` 富文本标签没有被改动；制作人员滚动文本还要求保留原有行数，以免纵向错位。
- 新译文若引入新的汉字，会自动加入字体；若引入 ZCOOL KuaiLe 不包含的拉丁字符，需要扩充 `assets/fonts/NotoSansSC-Bold-fallback.ttf`（当前仅包含 `É`）。
- 人名、品牌名与 Logo 不翻译；`INFO_*` 条目在游戏界面中不显示，保持原样。

## 从原版重建

需要 Python 3.10+（本项目在 3.12 上验证）与 Windows 的 .NET Framework 4.x（仅运行预编译的 dnlib 补丁器时需要）。玩家安装补丁不需要这些依赖。

```powershell
pip install -r tools\requirements.txt

# 1. 准备未修改的三个资源文件和原始程序集（均来自你合法拥有的游戏）
#    目录结构必须是：
#    .build\original\Mushroom_11_Data\resources.assets
#    .build\original\Mushroom_11_Data\sharedassets0.assets
#    .build\original\Mushroom_11_Data\sharedassets2.assets
#    .build\original\Mushroom_11_Data\Managed\Assembly-CSharp.dll
#    若你已经用本项目脚本安装过补丁，也可以从游戏目录 .m11-zh\backup 复制这四个文件。

# 2. 重建资源（校验原始 SHA-256 → 生成 Locale → 生成三套中文字体）
python tools\build_assets.py

# 3. 重建程序集补丁
python tools\build_assembly.py

# 4. 静态验证（可选传入 --original-dir 做深度差异检查）
python tools\verify_patch.py --original-dir .build\original

# 5. 生成 manifest.json、发布目录和 ZIP
python tools\make_release.py
```

构建脚本固定校验原版文件的 SHA-256，因此不会把其他版本或已经被修改的文件误当作输入。如果原版文件被 Steam 校验恢复过，重新确认路径即可。

如需重新编译 IL 补丁器（一般不需要，`tools/bin` 已包含可执行文件）：

```powershell
C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /codepage:65001 /target:exe /out:tools\bin\PatchMushroom11.exe /reference:tools\bin\dnlib.dll tools\PatchMushroom11.cs
```

更详细的工具说明见 [tools/README.md](tools/README.md)。

## 已知限制

- 仅制作简体中文，没有繁体中文。
- 仅对 Steam Windows 版 `v1.07 B4 / Unity 4.6.9f1` 测试；Mac、Linux、其他发行版本或其他构建可能不兼容。
- 游戏标题 Logo、Untame 标志、其他工作室 Logo 以及烘焙在图片里的少量品牌文字属于美术素材，保持原样。
- 中文采用手写感的 ZCOOL KuaiLe 字形，与部分原版英文展示字体风格不同；若追求完全一致的笔画风格，需要重新制作专门的中文美术字。
- 中英文切换沿用原版 `CGui.languageClick` 的循环逻辑与 `LANG` 偏好，没有额外添加语言设置界面。

## 版权与致谢

- 游戏、名称、故事、美术、音乐与原始字体归 **Untame** 及其合作方所有。
- 中文字形使用 **ZCOOL KuaiLe Regular**（SIL OFL 1.1）；拉丁补充字形使用 **Noto Sans SC Bold** 的 `É` 子集（SIL OFL 1.1）。
- 资源处理使用 **UnityPy**（MIT），程序集补丁使用 **dnlib**（MIT），字形处理使用 **Pillow / NumPy / SciPy / fontTools**。
- 感谢所有让这款小小的蘑菇游戏被更多中文玩家看到的人。

本项目原创脚本、文档与译文采用 [MIT 许可](LICENSE)；游戏原始素材及补丁中仍包含的原版资源不因此改变归属，详见 [NOTICE.md](NOTICE.md)。
