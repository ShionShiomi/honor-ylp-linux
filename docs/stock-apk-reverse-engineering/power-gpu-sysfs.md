# 其他应用里的电源 / GPU / 显示 / 存储节点

对 260 个 APK/APKS 的全部 DEX 做了 `/sys`、`/proc` 路径扫描（见
[README](README.md) 的复现方法），除 detectrepair 外命中的有实际意义的路径如下。
所有路径都是 DEX 字符串池原文，不代表本机内核一定有该节点。

## Power / 电池 / 充电

| 应用 | 路径 |
|---|---|
| `com.android.systemui` | `/sys/class/hw_power/power_ui/max_power`、`/sys/class/hw_power/soc_decimal/soc`、`/sys/class/hw_power/soc_decimal/start`、`/sys/class/power_supply/Battery/capacity`、`/sys/class/power_supply/Battery/temp` |
| `com.hihonor.livewallpaper.paradise` | 同上的 `hw_power/power_ui/max_power`、`soc_decimal/soc`、`soc_decimal/start` |
| `com.hihonor.android.clone` | `/sys/class/power_supply/battery/charge_full_design`、`/sys/class/thermal/thermal_zone` |
| `com.hihonor.hncloud` | `/sys/class/thermal/thermal_zone` |
| `com.hihonor.android.hnaps` | `/sys/class/graphics/fb0/is_your_phone`、`/sys/class/graphics/fb0/lcd_fps_scence`、`/sys/class/graphics/fb0/lcd_model` |
| `com.hihonor.hiview` | `/sys/class/graphics/fb0` |
| `com.hihonor.id` | `/sys/block/mmcblk0/device/` |

解读：

- `hw_power/power_ui/*`、`soc_decimal/*` 是 Honor 的充电/电量 UI 定制节点；
  `power_supply/Battery/*` 是标准 Linux power_supply 类，主线里会以同名类出现。
- `charge_full_design` 是电池设计容量（标准节点），可以用来核对电池信息。
- `lcd_fps_scence`、`is_your_phone`、`lcd_model` 是 Honor 显示定制；`lcd_model` 在
  detectrepair 里也出现。

## GPU / 性能

| 应用 | 路径 |
|---|---|
| `com.hihonor.iaware` | `/sys/class/devfreq/gpufreq/gpu_scene_aware/utilisation`、`/sys/class/devfreq/gpufreq/mali_ondemand/utilisation` |
| `com.hihonor.game.kitserver` | `/sys/class/devfreq/gpufreq/cur_freq`、`/sys/devices/system/cpu/` |
| `com.hihonor.wpslauncher` | `/sys/class/kgsl/kgsl-3d0/gpu_busy_percentage`、`/sys/class/kgsl/kgsl-3d0/gpubusy` |
| `com.hihonor.android.airsharing` | `/sys/devices/platform/soc/aa00000.qcom`、`/sys/devices/system/cpu/cpufreq/` |
| `com.hihonor.youku.video` | `/sys/class/devfreq/` |
| `com.hihonor.android.chr` | `/proc/sysrq-trigger`、`/sys/kernel/ssrdump_reason/fulldump_reason_config`、`/proc/net/wlan/hnWifiLogCfg` |

解读：

- `kgsl-3d0` 是 Qualcomm Adreno 的 GPU 驱动节点，`gpu_busy_percentage` / `gpubusy` 在读
  GPU 利用率；`devfreq/gpufreq/...` 是通用 devfreq 接口。主线驱动不同，但这些名字
  证明本机是 Adreno/KGSL 体系（与 SM8850 一致）。
- `iaware` 里的 `mali_ondemand` 更像通用遗留字符串，存在不等于本机用 Mali（本机 GPU 是
  Adreno，另有 `kgsl` 证据）。

## 系统信息 / 存储 / 调试

| 应用 | 路径与用途 |
|---|---|
| `com.hihonor.hiview` | `/proc/app_info`、`/proc/bootdevice/product_name`、`/proc/ddr_info`、`/proc/meminfo_spec`、`/sys/class/mmc_host/mmc0/mmc0:0001`、`/sys/class/sensors/sensorhub_dump`、`/sys/devices/system/cpu/present` |
| `com.hihonor.camera` | `/sys/bus/platform/drivers/honor`、`/sys/class/mmc_host/mmc1` |
| `com.hihonor.phoneservice` | `/sys/block/mmcblk0/device/`、`/sys/class/net/wlan0/address`、`/proc/version` |
| `com.hihonor.magichome` | `/sys/class/net/wlan0/address`、`/sys/devices/system/cpu/` |
| `com.android.packageinstaller` | `/proc/cpuinfo` |

解读：

- `/proc/bootdevice/product_name`、`/proc/ddr_info`、`/proc/meminfo_spec`、
  `/proc/app_info` 是 Honor 内核的启动身份/内存信息节点，做移植时可以用来读取
  硬件版本、DDR 型号确认；主线内核里这些节点不一定存在，但可以对比 bootloader 传参。
- `/sys/class/sensors/sensorhub_dump` 是 SensorHub 的调试/转储节点。
- `/proc/bootdevice/life_time_est_typ_a|b`、`/proc/bootdevice/pre_eol_info` 在
  detectrepair 里也出现（UFS 寿命估算），上述 hiview 的存储节点可配合使用。

## 没有系统级价值但顺带看到的

- `com.hihonor.health`、`com.baidu.input_hihonor`、`com.baidu.swan`、`com.hihonor.youku.video`
  等命中的多是第三方 SDK/Crashlytics 的 `/proc/meminfo`、`/proc/stat`，不具硬件参考价值。
- `com.android.incallui` 的 `/sys/bus/i2c/drivers/apds990x/2-0039/ps_phone_status` 是
  Android 电话/Sensor 通用遗留路径（APDS990x 是旧款光感/接近芯片驱动示例），不是本机
  平板的实际传感器型号；不要据此判断硬件。
