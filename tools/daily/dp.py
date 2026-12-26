# SPDX-License-Identifier: GPL-2.0-only
"""Apply the very same Board Support includes to the symbol-free daily DTB."""
from pathlib import Path
from subprocess import check_output as run
import hashlib
import tempfile

SOC = "/soc@0/"
RSC = SOC + "rsc@18900000/"
PD = RSC + "power-controller"
MDSS = SOC + "display-subsystem@9800000"
DPU = MDSS + "/display-controller@9801000"
DP = MDSS + "/displayport-controller@9ad2000"
CC = SOC + "clock-controller@9ba2000"
PHY = SOC + "phy@88e8000"
USB = SOC + "usb@a600000"
QU = SOC + "geniqup@ac0000"
BUS = QU + "/i2c@a8c000"
PINS = SOC + "pinctrl@f100000/qup-i2c3-data-clk-state"
WCD = BUS + "/typec-mux@e"
TYPEC = "/pmic-glink/connector@0"
APM = SOC + "remoteproc@6800000/glink-edge/gpr/service@1"
AUDIO = "/sound/dp0-dai-link"


def ep(node, port):
    return f"{node}/ports/port@{port}/endpoint"


labels = dict(mdss=MDSS, dispcc=CC, rpmhpd=PD, gcc=SOC + "clock-controller@100000",
              rpmhpd_opp_low_svs=PD + "/opp-table/opp-64",
              rpmhpd_opp_svs_l1=PD + "/opp-table/opp-192",
              rpmhpd_opp_nom=PD + "/opp-table/opp-256",
              bi_tcxo_div2="/clocks/bi-tcxo-div2", bi_tcxo_ao_div2="/clocks/bi-tcxo-ao-div2",
              sleep_clk="/clocks/sleep-clk", mdss_dsi0_phy=MDSS + "/phy@9ac1000",
              mdss_dsi1_phy=MDSS + "/phy@9ac4000", dpu_intf0_out=ep(DPU, 2),
              usb_dp_qmpphy=PHY, usb_dp_qmpphy_dp_in=ep(PHY, 2), usb=USB,
              i2c3=BUS, qup_i2c3_data_clk=PINS, qupv3_1=QU, gpi_dma1=SOC + "dma-controller@a00000",
              l15b=RSC + "regulators-0/ldo15", q6apm=APM, q6apmbedai=APM + "/bedais")


def compile_tree(k, old, target, *, camera=False, landscape=False):
    base = ("2b673ffbb7ad9e24c378071a82e85eb893e7b4555bd2defb4b5bcfa249d77249" if camera else
            "000d922076124a3be4154b477db95f01588e596eedcc6d535c186121ac9f33ce")
    if landscape:
        assert camera
        base = "87fb887ce71b359a7c41099db4ee659e53f440360c43a7a54b27e355e838d85f"
    assert hashlib.sha256(old.read_bytes()).hexdigest() == base
    original = run(["dtc", "-q", "-I", "dtb", "-O", "dts", old])
    symbols = "".join(f"{key}: &{{{node}}} {{}};\n" for key, node in labels.items())
    folder = k / "arch/arm64/boot/dts/qcom"
    sources = [folder / f"honor-ylp-w00-dp{s}.dtsi" for s in ("", "-audio")]
    layer = run(["cc", "-E", "-P", "-nostdinc", "-D__DTS__", "-DYLP_DUAL_DSI",
                 "-I", k / "include", "-x", "assembler-with-cpp", *sources])
    tree = run(["dtc", "-q", "-I", "dts", "-O", "dtb", "-E", "graph_endpoint"],
               input=original + symbols.encode() + layer)
    with target.open("xb") as f:
        f.write(tree)


def check(file, old=None):
    def cells(path, prop="phandle"):
        return [int(v) for v in run(["fdtget", "-tu", file, path, prop]).split()]

    def string(path, prop):
        return run(["fdtget", file, path, prop]).decode().strip()

    run(["dtc", "-q", "-I", "dtb", "-O", "dts", "-E", "gpios_property",
         "-E", "interrupts_property", "-E", "graph_endpoint", file, "-o", "/dev/null"])
    for node in (MDSS, DP, QU, BUS, PHY, USB, labels["gpi_dma1"]):
        assert string(node, "status") == "okay", node
    for x, y in [(ep(DPU, 2), ep(DP, 0)), (ep(DP, 1), ep(PHY, 2)),
                 (ep(USB, 0), ep(TYPEC, 0)), (ep(USB, 1), ep(PHY, 1)),
                 (ep(PHY, 0), ep(TYPEC, 1)), (ep(TYPEC, 2), ep(WCD, 0))]:
        assert cells(x, "remote-endpoint") == cells(y) and cells(y, "remote-endpoint") == cells(x)
    assert string(USB, "dr_mode") == "otg" and string(USB, "maximum-speed") == "super-speed-plus"
    assert cells("/pmic-glink", "orientation-gpios") == cells(SOC + "pinctrl@f100000") + [60, 0]
    assert cells(WCD, "vdd-supply") == cells(labels["l15b"]) and cells(WCD, "reg") == [14]
    assert cells(BUS, "clock-frequency") == [100000] and cells(PINS, "bias-pull-up") == [2200]
    for node in (WCD, PHY):
        assert not cells(node, "mode-switch") and not cells(node, "orientation-switch")
    assert cells(DP, "interrupts-extended") == cells(MDSS) + [12]
    assert cells(DP, "phys") == cells(PHY) + [1]
    assert cells(DP, "assigned-clock-parents") == sum((cells(PHY) + [i] for i in (1, 2, 2)), [])
    assert cells(DP, "assigned-clocks") == sum((cells(CC) + [i] for i in (22, 26, 28)), [])
    assert cells(ep(DP, 1), "data-lanes") == [0, 1, 2, 3]
    assert cells(ep(DP, 1), "link-frequencies") == [0, 1620000000, 0, 2700000000, 1, 1105032704]
    assert cells(CC, "clocks")[5:9] == cells(PHY) + [1] + cells(PHY) + [2]
    if not old:
        return
    assert cells(AUDIO + "/cpu", "sound-dai") == cells(APM + "/bedais") + [104]
    assert cells(AUDIO + "/codec", "sound-dai") == cells(DP)
    assert cells(AUDIO + "/platform", "sound-dai") == cells(APM)
    # Remove just the documented new nodes/properties and restore the three
    # changed properties. This also checks every original phandle and DSI PLL.
    def canonical(path):
        return run(["dtc", "-q", "-s", "-I", "dtb", "-O", "dts", path])

    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "undo.dtb"
        copy.write_bytes(file.read_bytes())
        for node in (DP, WCD, TYPEC + "/ports/port@2", AUDIO):
            run(["fdtput", "-r", copy, node])
        for node in (ep(PHY, 2), ep(DPU, 2)):
            run(["fdtput", "-d", copy, node, "remote-endpoint", "phandle"])
        run(["fdtput", "-d", copy, PHY, "mode-switch"])
        run(["fdtput", "-d", copy, BUS, "clock-frequency"])
        run(["fdtput", "-ts", copy, BUS, "status", "disabled"])
        run(["fdtput", copy, PINS, "bias-pull-up"])
        orig = run(["fdtget", "-tu", old, CC, "clocks"]).split()
        now = cells(CC, "clocks")
        assert now[:5] + [0, 0] + now[9:] == list(map(int, orig))
        run(["fdtput", "-tu", copy, CC, "clocks", *orig])
        assert canonical(copy) == canonical(old), "unrelated daily DT change"
