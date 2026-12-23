# mmitest 与 projectmenu：工厂测试与工程菜单

## com.hihonor.mmitest

- 版本 10.0.0.1（platformBuildVersion 16）
- 大小 5,826,741 B
- SHA-256 `ab7acf3f44c3d30c96b0a53d8ad49601694b2cc8f0e12c389ee29379d4cbb664`
- 只有 `classes.dex` + `resources.arsc`，无 `.so`；DEX 字符串池约 17,491 条
- 入口 Activity（来自 projectmenu 里的 `am start` 字符串）：
  `.MMITestAudioSimple`、`.MMITestAutoSimple`、`.MMITestBackupBoard`、
  `.MMITestFactoryExtend`、`.MMITestManuNormal`、`.MmiFactorySimple`、
  `.MmiManualSimple`、`.MmiSingleItemMenu`

### 测试分类（`com/hihonor/mmitest/items/<分类>` 的类数量）

| 分类 | 类数（含内部类） | 分类 | 类数 |
|---|---|---|---|
| sensor | 97 | display | 34 |
| camera | 83 | vibrator | 22 |
| connectivity | 36 | battery | 21 |
| audio | 36 | light | 12 |
| fingerprint | 11 | storage | 10 |
| other | 10 | key | 10 |

### 能对上的硬件校准/自检项（DEX 字符串）

- `AmbientLightCalibrateTest`、`ApproachCalibrateTest`、`ApproachOpenTest`、
  `ApproachLightToFModeCalibration`、`AiKeyTest`、`AiSensorSelfTest`、
  `SensorSelfTest*`、`AllSensor`
- 错误码/字段：`AMBIENT_LIGHT_CALIBRATE_HALL_SENSOR_IS_NULL`、
  `AMBIENT_LIGHT_CALIBRATE_POWER_KEY_IS_PRESSED`、`APPROACH_CALIBRATE_SUCCESS`、
  `BACK_CAMERA_FOCUS_TEST`、`BACK_CAMERA_TOF_CEC_TEST`、`BACK_CAMERA_PDAF_*`、
  `BACKLIGHT_SCENE_APL/FACTORY/HBM/HIGH_ACCURACY/RESET`、`AUXILIARY_MIC_*`、
  `AUTO_EXEC_MIC_ITEMS`、`AUTO_EXEC_WIFI_ITEMS`
- 诊断过程文件/目录：
  - `/data/fingerprint_mmi_test/result_show_image/`（`Image_bad_pixel.bmp`、`Image_snr.bmp`）
  - `/data/manufac/configs/mmi/`
  - `/data/log/mmi`
- 直接出现的设备节点：`/dev/radio0`、`/dev/wlanfty_ver`
- 音频/Vibrator/SmartPA 测试资源：`res/raw/smartpa_test.wav`、`smartpa_calibrate_test.mp3`、
  `receiver_test.mp3`、`speaker_test.mp3`、`modem_loop_test.mp3`、
  `video_interpolation_test.mp4`

### 能看出的接口调用

DEX 里没有 `vendor.honor.hardware.*` 字符串；能确认的引用是公开/隐藏 Android API 与
Hihonor 的隐藏库：

- `android.hardware.SensorManager`、`android.hardware.camera2.*`、
  `android.hardware.InputManager`、`android.hardware.ConsumerIrManager`
- `com.hihonor.android.hardware.fmradio.{FmConfig,FmReceiver}`（FM 测试）
- `com.hihonor.android.cust.HwCfgFilePolicy`（读 `/data/manufac/configs/mmi/` 下配置）
- `com.hihonor.android.fsm.HwFoldScreenManagerEx`（折叠屏状态，通用库，不代表本机形态）

说明：这个应用大部分硬件操作走 Android Framework 或内部 provider，DEX 里看不出具体
寄存器/节点操作。它的价值在于**列出了 Honor 自己认为需要测哪些硬件项、按什么顺序、
用哪些判定阈值**，可以作为 Linux 下单板验证的清单。

## com.hihonor.android.projectmenu

- 版本 10.0.1.1（platformBuildVersion 16）
- 大小 2,207,610 B
- SHA-256 `007451135796c07f3c3f87dce4bf8ef19487f06ac2ea188eae93ff4f6c93d170`
- 无 `.so`，有 `lib/projectmenu_jni` 相关字符串（`nativeGetOeminfo`）

### 关键字符串

```text
getOemUnlockEnabled / isOemUnlockEnabled ... persistent_data_block is null
getOemInfo / nativeGetOeminfo
isFactoryVersion
--factory_sd_update
--wipe_data_factory_menu
IS_RUN_MODE_FACTORY / IS_FACTORY_STAGE
IS_MMITEST_FACTORY_PWR_OFF
JOB_RESTORE_FACTORY
doJob, restorefactory
/xml/factory_allowed_apps_profile.xml
am start com.hihonor.android.projectmenu/.ProjectMenuActivity
am start com.hihonor.android.projectmenu/.job.BatteryCharge$BatteryChargeActivity
am start com.hihonor.android.projectmenu/.job.SnQrCode$SnQrCodeActivity
am start com.hihonor.mmitest/.MMITestAudioSimple
...（mmitest 的 8 个入口，见上）
ro.projectmenu.chargemaxlevel
ro.projectmenu.chargeminlevel
ro.projectmenu.discharge
ro.projectmenu.upgrademinvol
sys.factory_pwr_ctrl
sys.projectmenu.socket_init_success
onCreate, not in factory stage, ... finish service
```

### 解读

- `isOemUnlockEnabled` 是反射调用 `PersistentDataBlockManager` 的
  `getOemUnlockEnabled`（日志字符串里带 `persistent_data_block is null`，说明它只读
  OEM 解锁开关状态），**不是解锁工具**。
- `projectmenu_jni` / `nativeGetOeminfo` 读取 Honor 的 OEM 信息（机型、序列等），属于
  工程菜单信息展示。
- 工厂模式由 `ro.*` / `sys.*` 属性与 `IS_FACTORY_STAGE` 之类开关控制；`--wipe_data_factory_menu`
  与 `JOB_RESTORE_FACTORY` 对应恢复出厂流程。
- 对主线移植的直接帮助有限，价值是知道系统的工厂测试入口和 OEM 信息接口名字。
- 注意：projectmenu 的大部分功能依赖 Honor framework 的隐藏 API，在主线 Linux 下不存在；
  只有命令字符串有参考意义。
