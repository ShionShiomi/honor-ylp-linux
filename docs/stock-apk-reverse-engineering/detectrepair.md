# detectrepair：硬件诊断应用里的内核接口

- 包名：`com.hihonor.detectrepair`
- 版本：16.0.1.250（versionCode 160001250，platformBuildVersion 15）
- 大小：49,420,985 B
- SHA-256：`f8e5859e0fca1d5763a811d17b3176ab954ed4814c7f1a3c72a2028bd73f64f0`
- 结构：`classes*.dex`、13 个 `lib/arm64-v8a/*.so`、约 3800 个条目；assets 下有
  20 份 `FaultTreeRules_*.xml` 和 20 份 `FaultTrees_*.xml`。

## 1. sysfs / proc 节点（DEX 字符串池）

以下 `sysfs` 路径出现在 `classes*.dex` 的字符串池里，共 30 条（去重后；另有 `/proc/stat`）：

```text
/sys/class/graphics/fb0/lcd_model

/sys/class/hw_power/charger/charge_data/Ibus
/sys/class/hw_power/charger/charge_data/Vbus
/sys/class/hw_power/charger/charge_data/cin_limit
/sys/class/hw_power/charger/charge_data/enable_charger
/sys/class/hw_power/charger/charge_data/iin_runningtest
/sys/class/hw_power/charger/charge_data/regulation_voltage
/sys/class/hw_power/charger/charge_data/temp_current_iin
/sys/class/hw_power/charger/direct_charger
/sys/class/hw_power/charger/direct_charger_sc
/sys/class/hw_power/charger/wireless_charger
/sys/class/hw_power/interface/cycle_info
/sys/class/hw_power/power_cali/reset
/sys/class/hw_power/power_ui/icon_type

/sys/class/power_supply/Battery/capacity
/sys/class/power_supply/Battery/charge_full
/sys/class/power_supply/Battery/charge_full_design
/sys/class/power_supply/Battery/cycle_count
/sys/class/power_supply/Battery/fcp_status
/sys/class/power_supply/Battery/temp
/sys/class/power_supply/battery/capacity
/sys/class/power_supply/battery/charge_full
/sys/class/power_supply/battery/charge_full_design
/sys/class/power_supply/battery/cycle_count
/sys/class/power_supply/battery/temp

/sys/class/sensors/als_sensor/als_calibrate_after_sale
/sys/class/sensors/als_sensor/als_calibrate_under_tp
/sys/class/sensors/als_sensor/set_als_under_tp_calidata
/sys/devices/platform/honor_sensor/ps_support_mode
/sys/devices/platform/honor_sensor/ps_switch_mode
```

`/sys/class/leds/lcd_backlight0/brightness` 出现在 `lib/arm64-v8a/` 的 `.so` 字符串里。

## 2. assets 配置和故障树规则里的节点

`assets/log_collection_config.xml`、`feedback_config_v1.xml`、`FaultTreeRules_*.xml`、
`NotifyFaultTreeRules_Storage.xml` 里还有：

```text
/dev/block/by-name/bootfail_info
/dev/block/by-name/rrecord
/dev/block/by-name/xbl_sc_logs
/proc/bootdevice/life_time_est_typ_a
/proc/bootdevice/life_time_est_typ_b
/proc/bootdevice/pre_eol_info
/sys/devices/virtual/hw_power/battery/isc
/sys/class/hw_power/power_ui/water_status
/sys/class/power_supply/Battery/charge_full
/sys/class/power_supply/Battery/charge_full_design
/sys/class/power_supply/Battery/cycle_count
```

其中 `/dev/block/by-name/*` 和 `/proc/bootdevice/*` 都很明显是给日志采集/存储健康
用的：`bootfail_info`、`rrecord`、`xbl_sc_logs` 是块设备分区名；`life_time_est_typ_a|b`
和 `pre_eol_info` 是 UFS/eMMC 寿命估算（`/proc/bootdevice` 是 Honor/QCOM 内核节点）。

## 3. HIDL / AIDL 服务与接口名

来自 `.so` 的导入/链接名与字符串，以及 DEX 类描述符：

| 接口 | 类型 | 出处 |
|---|---|---|
| `vendor.honor.hardware.power@1.0` (`IHWPower`) | HIDL | `libHnDetectRepair_power_jni.so`、DEX 字符串 |
| `vendor.honor.hardware.sensors@1.0` / `@1.2` / `@2.0` (`ISensors`) | HIDL | `libHnDetectRepair_sensor12_jni.so`、`sensor20_jni.so` |
| `vendor.honor.hardware.tp@1.0` (`ITouchscreen`) | HIDL | DEX 字符串 |
| `vendor.honor.hardware.hwdisplay@1.0` / `@1.1`、`hwdisplay.displayengine@1.2` | HIDL | DEX 字符串 |
| `vendor.honor.hardware.side_press_button` (`ISidePressButton`、`ISPBKeyEventCallback`、`ISPBInt`、`ISPBIntString`、`ISPBLoopIntervel`) | HIDL / AIDL 名称 | DEX 类描述符、SO 符号 |
| `vendor.honor.hardware.biometrics.fingerprint@2.1` / `@2.2` | HIDL | SO 符号 |
| `registerAiClientNative` / `registerAIPhotoKey` / `getDownAIKeys` / `getMediaId` | AIDL 客户端封装（AI 键） | DEX 字符串 |

`side_press_button` 就是平板侧边 AI 键/拍照键的 vendor 接口；诊断应用通过它注册回调，
读取按键事件和 mediaId，不是给 Linux 输入子系统用的路径。

## 4. 诊断功能分类（DEX 包名）

- `logfeedbackmanager/*`（约 225+ 个类）——日志抓取和反馈
- `plugins/softwaredetect/*`、`pluginsdk/*`——软件类检测
- `selfdiagnosis/*`、`fielddiagnosis/*`、`remotediagnosis/*`、`remoterepair/*`
- `communicationdetect/{sim,communication,utils}`、`wirelessdetect/{wifi,bluetooth,gps}`
- `displaydetect/{touch,lcd,lcddrop}`、`assistdetect/{stylus,keyboard,fan,infrared}`
- `audiodetect/detect`、`calibrate/camera`
- `repairengine/*`、`detectengine/manager`、`faulttreeengine/model`

`assistdetect/stylus` 用的是标准 Android `MotionEvent` 的
`ACTION_HOVER_ENTER/EXIT/MOVE` 和 `AXIS_PRESSURE`，属于输入事件级检测；没有直读触控笔
驱动的私有节点。

## 5. FaultTrees 覆盖的硬件

`assets/FaultTrees_<类>.xml` 共 20 个文件、91 棵故障树（每棵有 `<Fault-Tree id=...>`），
涵盖：

| 分类 | 棵树数 | 示例 id |
|---|---|---|
| Sensor | 4 | `Sensor_gravity`、`Sensor_gyro`、`Sensor_Compass`、`Sensor_vibrator` |
| Camera | 12 | `Camera_CanNotFocus`、`Camera_FlashNotFlash`、`Camera_AUTO_FUCOS_ERROR_REAR` |
| Charger | 10 | `Charge_not_charging`、`Charge_fast_direct_charge_issue`、`Charge_otg_abnormal` |
| Audio | 8 | `Audio_SpkVoiceNoice`、`Audio_MainMICVoice`、`Audio_earphone_test` |
| LCD | 7 | `LCD_hardware_malfunction`、`LCD_freeze`、`LCD_tplcd_sn`、`LCD_LCD_3101` |
| Battery | 6 | `Battery_Battery_self_test`、`Battery_battery_not_charging` |
| Application / Performance / Reliability | 9/5/5 | `Reliability_bootfail_1301`、`Reliability_reboot`、`Performance_slow` |
| TP | 3 | `TP_TP_1`、`TP_TP_2`、`TP_Freeze` |
| PowerThermal | 3 | `PowerThermal_thermal_configs`、`PowerThermal_high_power_consumption_3067` |
| Fingerprint / Storage / Security / ECOM | 2 each | `Storage_Internal_Aging`、`Fingerprint_FP_enrol` |
| Bluetooth / GPS / NFC / WIFI | 1 each | `WIFI_wifi_switch`、`NFC_NFC_detection` |

对应还有 20 份 `FaultTreeRules_*.xml`（规则阈值，按 `name="rule_..."` 命名，如
`rule_acc_data_stuck`），对移植的用处是知道每类故障看什么指标、怎么判，不是驱动实现。

## 6. 对主线 Linux 移植的用法

1. **电源/充电**：`hw_power` 类节点给的是 Honor 私有充电逻辑的语义——`direct_charger`、
   `direct_charger_sc`（SC 应该是 switch charger / 电荷泵）、`wireless_charger`、
   `charge_data/{Ibus,Vbus,cin_limit,regulation_voltage,iin_runningtest}`。
   主线里这些会换成语义相近的 `power_supply` 属性，但对照这些字段能知道 vendor
   内核/用户态曾读取哪些量（电流、输入限流、调节电压、温度补偿），做电池驱动时少猜。
2. **传感器**：`als_sensor` 的 after-sale/under-tp 校准节点和 `honor_sensor` 的 ps 节点
   说明 ALS/接近传感器在 vendor 侧有校准数据写入接口；主线接近传感器驱动可以按这个思路
   留出校准/原始数据入口。
3. **显示**：`fb0/lcd_model`、亮度 `lcd_backlight0/brightness`——做面板命名、手动背光
   测试时可用。
4. **存储健康**：`/proc/bootdevice/life_time_est_typ_a|b`、`pre_eol_info` 是标准
   UFS/eMMC 健康节点，主线里也能用来检查板子存储状态（如果 bootloader/内核保留了该节点）。
5. **自检清单**：故障树覆盖的项（充电、USB OTG、传感器、LCD、TP、指纹、摄像头、音频、
   WiFi/BT/GPS/NFC、存储老化）可以直接当作板子移植后逐项验证的顺序参考。
