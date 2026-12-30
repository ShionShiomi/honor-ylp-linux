# 平板远程访问：IPv6 + Cloudflare DDNS（不占 VPN，可与 Clash 共存）

手机 Android 同一时刻只能有一个 VPN 服务，Tailscale 与 Clash TUN 冲突，所以平板的长期远程入口改为：

- 域名：`ylp.shione.dev` → AAAA 记录 → 平板 `wlp1s0` 的稳定 IPv6（隐私稳定地址 `mngtmpaddr`）
- 记录：zone `shione.dev`（`80ac9e49ff457d811be930baf6c715a6`），record id `878a5c78d001092b3414d43da39081df`，TTL 120，不代理（SSH 不能过 CF 代理）
- 手机 SSH 配置：`~/.ssh/config` 的 `Host ylp` 与 `Host shiocore6`；IP 直连使用 `shio@2409:8a55:d2b2:5ef0:3eb0:f523:1a2a:16e3`
- 不需要任何 VPN；手机 Clash TUN 可继续开，若域名被 Clash 截走，规则里把 `DOMAIN-SUFFIX,ylp.shione.dev` 设为 DIRECT

## 平板侧 DDNS 实现

- `/usr/local/bin/cf-ddns-ipv6.sh`：取 `ip -6 -o addr show dev wlp1s0 scope global` 里带 `mngtmpaddr` 的地址，调用 Cloudflare API 比对并 PATCH AAAA 记录
- Token：`/home/shio/.config/cf-ddns/token`（600，属主 shio）；脚本只用 `Authorization: Bearer`，不落日志
- 用户级 systemd：`~/.config/systemd/user/cf-ddns.service` + `cf-ddns.timer`（OnBootSec=30s，OnUnitActiveSec=5m），`loginctl enable-linger shio` 开机即启动
- DHCP 前缀变化时最多 5 分钟内自动更新；换网/重拨后也可手动 `systemctl --user start cf-ddns.service`
- 三域名为 `shiocore.com` / `shioncore.com` / `shione.dev`；目前用 `shione.dev` 下 `ylp` 子域

## 其他备用入口

- 家里内网：`ssh shio@192.168.1.195`（无需 VPN）
- USB NCM：`ssh shio@192.168.7.2`（接数据线时）
- 临时：`ssh shiocore6`
- 若 ISP 收回公网 IPv6：可用 Cloudflare Tunnel（平板跑 cloudflared，另需 CF Zero Trust/Access 配置）或 frp 到有公网 IP 的 VPS
- Cloudflare token 曾出现在旧备份对话里，建议在控制台轮换一次（轮换后改 `/home/shio/.config/cf-ddns/token` 即可）
