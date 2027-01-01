# 版权与第三方说明

## 游戏本体与原始素材

- **Mushroom 11** 由 Untame 开发，原版游戏、名称、故事、美术、音乐、字体与原始资源文件的版权归其各自权利人所有。
- 本项目是**非官方、非商业的社区汉化**，与 Untame、Valve、Steam 没有隶属关系，也未获得官方认可。
- 本项目只分发修改后的汉化补丁文件、翻译文本、构建脚本与文档，不分发完整游戏，不提供绕过正版的任何机制。使用前请拥有正版游戏。
- 补丁中修改后的资源文件仍包含原版资源，因此其使用受原版游戏许可约束；请勿将这些补丁文件单独用于商业再分发。

## 字体

- 中文汉化字形使用 **ZCOOL KuaiLe（站酷快乐体）Regular** 渲染，版权归原作者所有，按 **SIL Open Font License 1.1** 发布。许可全文见 [assets/fonts/OFL.txt](assets/fonts/OFL.txt)。
- 为正确显示人名中的 `É`，构建流程还使用了 **Noto Sans SC Bold** 的一个仅含 `É` 的子集，版权归原作者所有，按 **SIL Open Font License 1.1** 发布。许可全文见 [assets/fonts/OFL-NotoSansSC.txt](assets/fonts/OFL-NotoSansSC.txt)。

## 构建与安装工具

- **UnityPy 1.26.3**（MIT）用于解析和重写 Unity 资源文件。
- **dnlib 2.1**（MIT）用于注入语言选项的 IL 补丁；许可全文见 [licenses/dnlib.LICENSE.txt](licenses/dnlib.LICENSE.txt)。
- **Pillow**、**NumPy**、**SciPy**、**fontTools** 用于字形栅格化、距离场生成与字体校验，各自按原许可发布；它们只在重新构建时需要，玩家安装补丁不需要 Python 环境。

游戏内制作人员名单、商标、工作室名称与个人姓名均保留原样，未主张任何额外权利。
