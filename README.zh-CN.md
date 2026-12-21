# PICO Robot

[English](README.md) · [下载候选安装包和场景源文件](https://github.com/Auromix/pico-robot/releases) · [构建](docs/build.md) · [扩展](docs/extensions.md)

把机器人放进一套 248 平方米的住宅，换一条手臂、摆一只杯子，再试试不同控制算法。Unreal Engine 5.8 在 PICO 上渲染，头显可以独立运行。连接 Mac 或 Ubuntu 后，可以把物理求解和自定义算法交给电脑。

![云栖客厅，Unreal 在 Mac 上的实际运行画面](docs/images/salon.png)

**当前为开发预览版。** 本页的住宅、机器人与菜单画面均由 Mac 上的 Unreal 实时渲染。新版还需在 PICO Space Pro 上复核双目画面、裸手和长时间运行表现。签名 APK 已用虚拟头显测试，可以单独查看[安卓双眼画面和模拟手势的测试条件](docs/testing.md#stereo-on-a-virtual-android-device)。

想先看房间和三台机器人抓取茶盒，可以从[发布页](https://github.com/Auromix/pico-robot/releases)下载 **Cloud-Home.mp4**。使用 Apple 芯片的 Mac 也可以[构建本地预览](docs/build.md#package-an-apple-silicon-preview-locally)，用键鼠体验。

## 先玩一次

1. 从 [Releases](https://github.com/Auromix/pico-robot/releases) 下载同一版本的 APK 和校验文件，阅读[安装包许可](unreal/BINARY-LICENSE.md)。在已开启开发者模式的头显上安装 APK。
2. 启动 **PICO Robot**，允许手部追踪。默认停在餐厨岛台，仿真处于暂停状态。用手指向按钮，拇指与食指捏合。使用手柄时扣扳机。
3. 在简洁菜单点 **抓取演示**。机器人会尝试夹起手下方的茶盒再放下。两指夹持依靠接触力和摩擦，物体有可能滑落。需要中止时点 **结束演示**。也可以在 **仿真** 里选 **垂直抓取**，再点 **运行**。
4. 想自己试，点 **复位**，在 **机器人** 里选机型和手臂，再到 **操控** 选择末端或关节。若菜单已经隐藏，把掌心朝上保持约 0.6 秒，或同时握住两个手柄的握持键。

```sh
adb devices -l
adb -d install -r pico-robot.apk
adb -d shell am start -n org.auromix.picorobot.unreal/com.epicgames.unreal.GameActivity
```

| Franka Panda | Galbot G1 One Golf | 宇树 G1，配 DEX1-1 |
| --- | --- | --- |
| ![Franka 夹起茶盒](docs/images/franka.png) | ![Galbot 夹起茶盒](docs/images/galbot_g1.png) | ![宇树 G1 夹起茶盒](docs/images/unitree_g1.png) |
| 单臂，7 个关节 | 双臂，每臂 7 个关节 | 双臂，每臂 7 个关节 |

| 菜单 | 可以做什么 |
| --- | --- |
| 场景 | 在 11 个观察位置之间切换，指向空地移动，查看门、抽屉和其他活动机构，或进入布局编辑。 |
| 机器人 | 选择 Franka Panda、Galbot G1 One Golf 或配 DEX1-1 的宇树 G1。双臂机型可选择左右臂。 |
| 操控 | 按 X、Y、Z 和 Rx、Ry、Rz 调整工具位姿，或逐关节调节。打开或闭合夹爪，检查输入设备。 |
| 仿真 | 切换单机和主机，复位、单步，选择手动控制、垂直抓取、腰踝微调或主机算法。 |
| 运行与暂停 | 运行时可捏住物体拖动，松手后由物理引擎继续求解。暂停后可按 2 毫秒单步推进。 |

菜单默认靠左。点 **帮助 → 菜单移到右侧** 可以换边，这次使用期间会记住你选的一侧。点 **收起** 回到简洁菜单，再点 **隐藏** 可以看完整的房间。翻掌唤回时，菜单会跟着当前朝向重新定位。

### 布置客厅

打开 **场景 → 客厅**，暂停仿真后点简洁菜单的 **编辑布局**。指向茶几上的相机捏住拖动，或用 **选择资产** 在列表中选它。可以每次平移 3 厘米、转动 15°，也可以移至另一处兼容台面。黄色外框提示该位置被占用或超出支撑面。编辑有撤销和重做。**保存并复位** 会把新布局作为下次仿真的起点，取消会放弃这次修改。

要用陶花瓶练习夹取，可以先点 **选择资产 → 陶花瓶 → 取下花枝**，再把空瓶移到餐厨岛台。花枝和细叶只参与显示，带着花枝从上方伸手，手腕可能穿过枝叶。取下后花枝会收起，选 **插回花枝** 可以恢复。保存布局会记住这个选择。

| 茶几上的物件 | 相机近景 | 手动操控 |
| --- | --- | --- |
| ![陶碗、书和遥控器](docs/images/coffee.png) | ![镜头刻字和皮革纹理](docs/images/rangefinder.png) | ![操控界面](docs/images/operation.png) |

「云栖」是随应用提供的首个场景。住宅包含 27 件可重新摆放的物品、11 个活动机构和 211 个静态碰撞体。柜门、冰箱门、抽屉、回弹按钮和台灯灯头有各自的运动约束。墙体、厨房固定柜和沙发等构成固定环境。可见细节与物理形状分别建模，例如杯把采用分体碰撞，书签、植物叶片和镜头刻字只参与显示。

## 查看和复用模型

| 格纹抱枕 | 边几陶瓶 | 胡桃木胡椒磨 |
| --- | --- | --- |
| ![抱枕的布面和嵌线](docs/images/pillow.jpg) | ![陶瓶的内壁和瓶口](docs/images/stoneware.jpg) | ![带滚花螺帽的胡椒磨](docs/images/grinder.jpg) |

这三张是从模型库取出单件 GLB 后用 Blender Cycles 渲染的。前两件可拆出复用，胡椒磨还可以在应用里移动和抓取。

从 [Releases](https://github.com/Auromix/pico-robot/releases) 下载 **Cloud-Home.html**。离线打开后，可旋转查看 31 种可交互单品和 11 组固定家具，还能拆看家具里的 95 个部件。

- **看材质**　选 **家具 → 羊毛转角沙发**，点中格纹抱枕、座垫或流苏盖毯。拖动旋转，滚轮放大，切到 **棚拍** 看 Blender 渲染的同一件模型。按 Esc 返回整件家具。
- **看物理形状**　搜索陶瓷杯，切到 **碰撞体** 检查杯把的空隙。选中抽屉，拖动滑块检查行程。
- **取用资产**　搜索「格纹抱枕」可直接下载它的 GLB 和原始摆放参数。批量下载可选 `Cloud-Home-Parts.zip`、`Cloud-Home-Furniture.zip` 或 `Cloud-Home-Objects.zip`。详见[模型库使用说明](docs/objects.md)。

需要直接改模型，可以用 Blender 4.5 LTS 打开 **Cloud-Home.blend**。在右上角的大纲视图里选 **01 · Furniture**，可以移动整组家具，也能单独旋转格纹抱枕。**02 · Movable** 包含 27 件可移动物品，**03 · Mechanisms** 包含 11 个活动机构。头显内可重新布置自由物体，固定家具的调整需重新构建场景。[了解建模流程](docs/authoring.md#edit-the-blender-file)

![离线查看器中的相机模型、物理参数和外轮廓尺寸](docs/images/inspector.png)

## 选择运行方式

| 设备 | 渲染、菜单与场景编辑 | 物理求解与算法 |
| --- | --- | --- |
| 仅 PICO | 头显 | 本地 MuJoCo 4.1.0，支持手动控制、内置抓取和腰踝微调 |
| PICO + Mac | 头显 | Mac 上的 Newton 1.9.0，支持外部 Python 算法 |
| PICO + Ubuntu | 头显 | 同一套 Newton 主机接口和算法入口 |

电脑端使用 Newton 的 `SolverMuJoCo` CPU 路径，固定步长 2 毫秒。USB 用于转发目标、布局和物理状态，画面由头显生成。切换机器人、场景或求解端会复位。

联机运行时，超过 250 毫秒的回复会被丢弃，仿真随即暂停。若已隐藏菜单，连接中断时简洁菜单会重新出现。检查 USB、主机程序和电脑负载后，点 **重连并复位**。应用会按已保存的布局重新开始，保持暂停，等你再次点 **运行**。也可以在 **仿真** 里切回单机。

在与 APK 版本匹配的源码目录执行以下命令。Python 3.12 和 C++ 编译器用于构建共用的运动学扩展。

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install '.[newton]'
pico-robot list
pico-robot doctor
pico-robot serve --usb --warmup all --policy pico_robot.policies.scan:create
```

`doctor` 会检查当前 USB 设备、APK 版本、手部权限和端口转发情况。多台设备同时连接时，用 `adb devices -l` 找到头显序列号，给 `doctor` 和 `serve` 都加上 `--serial 序列号`。连接前没有转发规则是正常的。

等待电脑显示 `127.0.0.1:49371`，在头显打开 **仿真 → 主机 · Newton**。连接后选择 **外部算法**，再点 **运行**。示例根据控制模式改变末端姿态或第一个关节。只想使用头显时，选回 **单机 · MuJoCo** 即可。

## 当前边界

三款教学机型均基于真实公开机器人描述，使用固定安装姿态，仿真范围是机械臂和夹爪。人形机器人的移动底盘、行走和平衡未接入。内置控制参数用于仿真，应用没有真机指令通道。

裸手是最小输入配置，需头显运行时提供有效手部关节。手柄也可以独立操作。应用不做数据采集、任务评分、模型训练或实景重建。

### 用腰环和腿环微调末端

这个可选算法在单机和联机模式都能用，默认关闭。需要头显支持身体追踪扩展，在系统内完成配对和校准。应用读取的是运行时估计的骨盆和双踝姿态。

1. 在 **操控 → 输入设备** 启用身体追踪，确认腰部和双踝都有信号。三处姿态均有效且站姿稳定后，**仿真 → 腰踝微调** 才会亮起。
2. 选好手臂，双脚分开站稳，点 **运行**。以此时的站姿为中心，轻移腰部，工具目标会在水平面缓慢跟随。保持夹爪开度、工具高度和朝向。
3. 前 1.8 厘米的晃动会被忽略，腰部侧移 9 厘米约对应末端平移 1.8 厘米。目标偏移上限 3 厘米。再次按运行会重设中心。追踪丢失或姿态突变会暂停并退回手动控制，信号恢复后需重新选择算法。

* [Mac 预览、Android 构建与安装](docs/build.md)
* [引入机器人、算法、求解器、场景和输入](docs/extensions.md)
* [住宅建模、光照与贴图来源](docs/authoring.md)
* [单独导入 31 种可交互单品和 11 组家具](docs/objects.md)
* [连接协议](docs/protocol.md) · [隐私说明](docs/privacy.md) · [验证](docs/testing.md) · [后续计划](docs/roadmap.md)
* [参与贡献](CONTRIBUTING.md) · [第三方声明](NOTICE.md) · [Apache-2.0](LICENSE)
