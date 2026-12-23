# stylus 服务包：不是触控笔驱动，是手写输入引擎

- 包名：`com.hihonor.featurelayer.sharedfeature.stylus`
- 版本：13.1.0.100；应用标签：`Stylus Service`
- 大小：90,012,250 B
- SHA-256：`fd8f1833781f50a866ee0ee26be604f5697c7e22dc6f2e83772608d818933ac7`
- 结构：`classes*.dex`、37 个 `.so`（68 MB，含 arm64-v8a 与 armeabi-v7a）、
  `assets/`（笔刷贴图、`dict.zip` 等）

## 结论（修正最初的判断）

最初以为 `libsginput.so`（13 MB）是触控笔输入协议库，看完字符串后确认它是
**搜狗输入法引擎**：

- `libsginput.so` 里有 `sogoupy`、`SogouInputLogicManager`、`CreateInputLogic`、
  `InputResult_get*`、`SGInput` 等符号；
- `wss://push-service.sginput.qq.com/ws`、`.sogouinput`；
- `libsjk.so` 是候选词/整句后处理（`PostReco*`、`mergeCandidates`），
  `libgraphicreco.so` 是图形/版面识别，`libestimatedPathLib.so` 是笔迹平滑和重绘
  （`StrokePoint`、`StrokeForm`），`libonnxruntime.so` / `libsuniabase*.so` 是模型推理与
  基础引擎；
- `libsginput.so` 里的 `uinput` 只是 `.sogouinput` 字符串的子串，没有 `/dev/hidraw`、
  `BluetoothGatt`、`/dev/input`、`ioctl` 这类硬件通信代码。

DEX 字符串中 `/sys`、`/proc`、`/dev` 路径 0 条。整个包没有触控笔与主机的配对协议、
GATT UUID、HID 报告描述符。

## 真正的用处

- 如果以后主线 Linux 上想要**手写识别**（把笔迹点序列识别成文字/公式），这里有现成的
  引擎和模型，但它是 Android 库，逆它比写驱动更费事，优先级远低于启动和显示。
- 触控笔在 Linux 下的支持应该看内核的 input/MotionEvent 路径（HID over I2C/BLE、
  `hid-multitouch`、`HID_SONY` 之类），以及蓝牙栈的 BLE HID。这个 APK 对笔驱动没有
  参考价值。

## 与触控笔检测有关的另一处（在 detectrepair 里）

`com.hihonor.detectrepair` 的 `assistdetect/stylus` 包会听标准 Android
`MotionEvent`：`ACTION_HOVER_ENTER/EXIT/MOVE`、`AXIS_PRESSURE`、`DEVICE_STYLUS`。
这只能说明系统能收到笔的悬停/压感事件，前提是底层驱动和框架已经工作；它不揭示笔的
私有协议。
