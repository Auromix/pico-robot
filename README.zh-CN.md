# PICO Robot

[English](README.md) · [下载候选安装包和场景源文件](https://github.com/Auromix/pico-robot/releases) · [构建](docs/build.md) · [扩展](docs/extensions.md)

把机器人放进一套 248 平方米的住宅，换一条手臂、摆一只杯子，再试试不同控制算法。Unreal Engine 5.8 在 PICO 上渲染，头显可以独立运行。连接 Mac 或 Ubuntu 后，可以把物理求解和自定义算法交给电脑。

![云栖客厅，Unreal 在 Mac 上的实际运行画面](docs/images/salon.png)

客厅、茶几和操作面板均取自 Mac 上运行的 Unreal 画面。头显使用移动端渲染，实际分辨率、色彩和帧率以设备为准。[验证记录及待测项](docs/testing.md)列出了各环境的证据。

## 先玩一次

1. 从 [Releases](https://github.com/Auromix/pico-robot/releases) 下载同一版本的 APK 和校验文件，阅读[安装包许可](unreal/BINARY-LICENSE.md)。在已开启开发者模式的头显上安装 APK。
2. 启动 **PICO Robot**，允许手部追踪。默认停在餐厨岛台，仿真处于暂停状态。用手指向按钮，拇指与食指捏合。使用手柄时扣扳机。
3. 在 **仿真** 里选 **垂直抓取**，点 **运行**。机器人会尝试夹起手下方的茶盒再放下。两指夹持依靠接触力和摩擦，物体有可能滑落。
4. 想自己试，点 **复位**，在 **机器人** 里选机型和手臂，再到 **操控** 选择末端或关节。若菜单已经隐藏，把掌心朝上保持约 0.6 秒，或同时握住两个手柄的握持键。

```sh
adb devices -l
adb -d install -r pico-robot.apk
adb -d shell am start -n org.auromix.picorobot.unreal/com.epicgames.unreal.GameActivity
```

| 菜单 | 可以做什么 |
| --- | --- |
| 场景 | 在 11 个观察位置之间切换，指向空地移动，查看门、抽屉和其他活动机构，或进入布局编辑。 |
| 机器人 | 选择 Franka Panda、Galbot G1 One Golf 或配 DEX1-1 的宇树 G1。双臂机型可选择左右臂。 |
| 操控 | 按 X、Y、Z 和 Rx、Ry、Rz 调整工具位姿，或逐关节调节。打开或闭合夹爪，检查输入设备。 |
| 仿真 | 切换单机和主机，复位、单步，选择手动控制、垂直抓取或主机算法。 |
| 运行与暂停 | 运行时可捏住物体拖动，松手后由物理引擎继续求解。暂停后可按 2 毫秒单步推进。 |

### 布置客厅

打开 **场景 → 客厅 → 编辑布局**。指向茶几上的相机捏住拖动，或用 **选择资产** 在列表中选它。可以每次平移 3 厘米、转动 15°，也可以移至另一处兼容台面。黄色外框提示该位置被占用或超出支撑面。编辑有撤销和重做。**保存并复位** 会把新布局作为下次仿真的起点，取消会放弃这次修改。

| 茶几上的物件 | 手动操控面板 |
| --- | --- |
| ![陶碗、书和遥控器](docs/images/coffee.png) | ![操控界面](docs/images/operation.png) |

「云栖」是随应用提供的首个场景。住宅包含 27 件可重新摆放的物品、11 个活动机构和 201 个静态碰撞体。柜门、冰箱门、抽屉、回弹按钮和台灯灯头有各自的运动约束。墙体、厨房固定柜和沙发等构成固定环境。可见细节与物理形状分别建模，例如杯把采用分体碰撞，书签、植物叶片和镜头刻字只参与显示。

想近距离看模型，可以从 [Releases](https://github.com/Auromix/pico-robot/releases) 下载 **Cloud-Home.html**。这个中英双语查看器可离线旋转 31 种单品，切换尺寸、碰撞体和 Blender 棚拍图。试试拉开抽屉，或从杯把中间看过去。单件物品可分别下载 GLB 和物理参数，完整模型库见[使用说明](docs/objects.md)。

![离线查看器中的相机模型、物理参数和外轮廓尺寸](docs/images/inspector.png)

## 选择运行方式

| 设备 | 渲染、菜单与场景编辑 | 物理求解与算法 |
| --- | --- | --- |
| 仅 PICO | 头显 | 本地 MuJoCo 4.1.0，支持手动控制和内置抓取 |
| PICO + Mac | 头显 | Mac 上的 Newton 1.9.0，支持外部 Python 算法 |
| PICO + Ubuntu | 头显 | 同一套 Newton 主机接口和算法入口 |

电脑端使用 Newton 的 `SolverMuJoCo` CPU 路径，固定步长 2 毫秒。USB 用于转发目标、布局和物理状态，画面由头显生成。切换机器人、场景或求解端会复位。超时后仿真暂停，需要明确重新连接。

在与 APK 版本匹配的源码目录执行以下命令。Python 3.12 和 C++ 编译器用于构建共用的运动学扩展。

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install '.[newton]'
pico-robot list
pico-robot serve --usb --warmup all --policy pico_robot.policies.scan:create
```

等待电脑显示 `127.0.0.1:49371`，在头显打开 **仿真 → 主机 · Newton**。连接后选择 **外部算法**，再点 **运行**。示例根据控制模式改变末端姿态或第一个关节。只想使用头显时，选回 **单机 · MuJoCo** 即可。

## 当前边界

三款教学机型均基于真实公开机器人描述，使用固定安装姿态，仿真范围是机械臂和夹爪。人形机器人的移动底盘、行走和平衡未接入。内置控制参数用于仿真，应用没有真机指令通道。

裸手是最小输入配置，需头显运行时提供有效手部关节。手柄可以独立操作。腰环和腿环依赖系统完成校准并提供身体追踪扩展，可用时把骨盆和左右踝部姿态交给算法。应用不做数据采集、任务评分、模型训练或实景重建。

* [Mac 预览、Android 构建与安装](docs/build.md)
* [引入机器人、算法、求解器、场景和输入](docs/extensions.md)
* [住宅建模、光照与贴图来源](docs/authoring.md)
* [单独导入 31 种 GLB 模型及其物理参数](docs/objects.md)
* [连接协议](docs/protocol.md) · [隐私说明](docs/privacy.md) · [验证](docs/testing.md) · [后续计划](docs/roadmap.md)
* [参与贡献](CONTRIBUTING.md) · [第三方声明](NOTICE.md) · [Apache-2.0](LICENSE)
