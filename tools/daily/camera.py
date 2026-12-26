# SPDX-License-Identifier: GPL-2.0-only
"""Add one chosen camera graph to the symbol-less, verified daily device tree."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
from subprocess import check_output
from tempfile import TemporaryDirectory

if not __debug__:
    raise SystemExit("validation requires assertions")

BASE = "000d922076124a3be4154b477db95f01588e596eedcc6d535c186121ac9f33ce"
S = "/soc@0/"
R = S + "rsc@18900000/"
T = S + "pinctrl@f100000"
B = S + "arbiter@c400000/spmi@c426000"
A = S + "isp@900b000"
F = S + "geniqup@8c0000/i2c@880000"
U = R + "power-controller/opp-table/"
LABELS = {
    "apps_rsc": R[:-1], "rpmhcc": R + "clock-controller",
    "rpmhpd": R + "power-controller", "rpmhpd_opp_low_svs_d1": U + "opp-56",
    "rpmhpd_opp_low_svs": U + "opp-64", "apps_smmu": S + "iommu@15000000",
    "camcc": S + "clock-controller@956d000", "cambistmclkcc": S + "clock-controller@1760000",
    "gcc": S + "clock-controller@100000", "gem_noc": S + "interconnect@31100000",
    "config_noc": S + "interconnect@1600000", "mmss_noc": S + "interconnect@1780000",
    "mc_virt": "/interconnect-1", "spmi_bus0": B, "tlmm": T,
    "l1d": R + "regulators-1/ldo1", "ylp_l3d": R + "regulators-1/ldo3",
    "ylp_l3i": R + "regulators-6/ldo3", "i2c8": F,
    "qup_i2c8_data_clk": T + "/qup-i2c8-data-clk-state",
}
PROFILES = {"front": (4,), "main": (1,), "main-cal": (1,), "main-af": (1,),
            "macro": (2,), "joint": (1, 2), "joint-front": (4, 1, 2), "all": (4, 1, 2)}
SENSORS = {
    4: (F, "ovti,ov08x40", 4, 500000000, 7, "ylp_l3d"),
    1: (S + "cci@941b000/i2c-bus@1", "ovti,ov13b10", 4, 560000000, 106, "ylp_l3i"),
    2: (S + "cci@941d000/i2c-bus@0", "smartsens,sc202cs", 1, 336000000, 105, "ylp_l3d"),
}


def node(src, label):
    """Copy the original SoC definition and its symbolic references, never phandle numbers."""
    result = re.findall(r"^([ \t]+)(" + label + r": [^{\n]+\{.*?^\1\};)", src, re.M | re.S)
    if len(result) != 1:
        raise ValueError(f"expected one node for {label}")
    return result[0][1] + "\n"


def layer(linux, profile):
    qcom = linux / "arch/arm64/boot/dts/qcom"
    src = (qcom / "kaanapali.dtsi").read_text()
    defs = src.split("\n/ {", 1)[0]
    phys = PROFILES[profile]
    devices = ["camss", *(f"csiphy{i}" for i in phys)]
    pins = ["cam_mclk4_default"] if 4 in phys else []
    for phy, controller in [(1, 0), (2, 2)]:
        if phy in phys:
            devices.append(f"cci{controller}")
            pins.extend(f"cci{controller}_i2c{m}_{state}" for m in (0, 1)
                        for state in ("default", "sleep"))
    defs += "\n/ {\n" + node(src, "csiphy_mxc_opp_table") + "};\n"
    defs += "&{/soc@0} {\n" + "".join(node(src, n) for n in devices) + "};\n"
    defs += "&tlmm {\n" + "".join(node(src, n) for n in pins) + "};\n"
    # Walk the tiny standalone wrappers, keeping the exact layer order.
    # The daily tree replaces the root DTS. cpp resolves only the .dtsi files.
    def includes(name):
        if name == 'kaanapali-honor-ylp-w00.dts':
            return ''
        if name.endswith('.dtsi'):
            return f'#include "{name}"\n'
        parts = []
        for line in (qcom / name).read_text().splitlines():
            line = line.strip()
            if not line or line.startswith(('//', '/*')):
                continue
            match = re.fullmatch(r'#include "([a-z0-9-]+\.dtsi?)"', line)
            if not match:
                raise ValueError(f"unrecognised standalone directive {line}")
            parts.append(includes(match[1]))
        return ''.join(parts)

    defs += includes(f'kaanapali-honor-ylp-w00-camera-{profile}.dts')
    return check_output(["cc", "-E", "-P", "-nostdinc", "-D__DTS__", "-I", linux / "include",
                         "-I", qcom, "-x", "assembler-with-cpp", "-"], input=defs.encode())


def decompile(path):
    return check_output(["dtc", "-q", "-I", "dtb", "-O", "dts", path])


def props(dts):
    result, stack = {}, []
    for line in dts.decode().splitlines():
        line = line.strip()
        if line.endswith("{"):
            stack.append(line[:-1].strip().strip("/"))
            result["/".join(stack)] = {}
        elif line == "};":
            stack.pop()
        elif stack and line.endswith(";"):
            name, _, value = line[:-1].partition(" = ")
            result["/".join(stack)][name] = value
    assert not stack
    return result


def verify(path, profile, original=None):
    tree = props(decompile(path))
    phys = PROFILES[profile]

    def cells(node, prop):
        return tuple(map(int, check_output(["fdtget", "-tu", path, node, prop]).split()))

    def ref(node):
        value, = cells(node, "phandle")
        return value

    def live(node):
        while node:
            if node not in tree or tree[node].get("status", '"okay"') not in ('"okay"', '"ok"'):
                return False
            node = node.rpartition("/")[0]
        return True

    if original:
        # Existing properties and numeric phandles must survive unchanged.
        allowed = {(LABELS["camcc"], "status")}
        if 4 in phys:
            allowed |= {(F, "status"), (F, "pinctrl-names"),
                        (LABELS["cambistmclkcc"], "status"),
                        (LABELS["qup_i2c8_data_clk"], "bias-pull-up")}
        old = props(original)
        # DEV19 checks every HLOS reservation and rejects extra children,
        # including IOVA-only nodes. A camera graph must not touch this tree.
        def reserved(nodes):
            return {path: values for path, values in nodes.items()
                    if path == "/reserved-memory" or path.startswith("/reserved-memory/")}

        assert reserved(tree) == reserved(old), "DEV19 reserved-memory mismatch"
        changed = {(p, key) for p, items in old.items()
                   for key, val in items.items() if tree[p].get(key) != val}
        assert changed == allowed, ("unexpected change", changed ^ allowed)
        if profile == "joint":
            # No additional properties or children on SE8, its pin group,
            # CAMBISTMCLKCC, or the front sensor's private supplies.
            for root in (F, LABELS["qup_i2c8_data_clk"], LABELS["cambistmclkcc"],
                         S + "phy@952b000", R + "regulators-0/ldo6",
                         R + "regulators-0/ldo11", R + "regulators-2/ldo2"):
                paths = {n for n in tree.keys() | old.keys()
                         if n == root or n.startswith(root + "/")}
                assert all(old.get(n) == tree.get(n) for n in paths), root
            for n in tree.keys() - old.keys():
                if n.startswith(T + "/"):
                    assert not re.search(r'"gpio(?:0|1|7|93)"', tree[n].get("pins", "")), n
    assert live(A) and live(LABELS["camcc"])
    assert live(LABELS["cambistmclkcc"]) == (4 in phys)
    assert live(F) == (4 in phys)
    if 4 in phys:
        assert "protected-clocks" not in tree[LABELS["camcc"]]
    else:
        assert cells(LABELS["camcc"], "protected-clocks") == (33, 34, 44)
    if profile == "joint":
        # Do not acquire PHY4 through CAMSS. The common CSID RX clock
        # is separate from CAM_CC_CSI4PHYTIMER_CLK[_SRC] and CSIPHY4_CLK.
        clocks = cells(A, "clocks")
        assert not any(provider == ref(LABELS["camcc"]) and clk in (33, 34, 44)
                       for provider, clk in zip(clocks[::2], clocks[1::2], strict=True))
        assert 0x952b000 not in cells(A, "reg")
        assert not any(n.startswith(A + "/ports/port@4/") for n in tree)
        assert F + "/camera@36" not in tree
    assert cells(A, "iommus") == (ref(LABELS["apps_smmu"]), 0x1c00, 0)
    assert "memory-region" not in tree[A] and "/reserved-memory/camera-iova" not in tree
    # of_translate_dma_region() consumes the DMA parent's address/size cells.
    assert cells(S[:-1], "#address-cells") == cells(S[:-1], "#size-cells") == (2,)
    assert cells(A, "iommu-ranges") == (0, 0x100000, 0, 0xfff00000)
    for i, (bus, name, lanes, hz, reset, low) in SENSORS.items():
        sensor = bus + "/camera@36"
        phy = S + f"phy@{0x9523000 + 0x2000 * i:x}"
        sink = f"{A}/ports/port@{i}/endpoint"
        assert live(sensor) == live(phy) == live(sink) == (i in phys)
        if i not in phys:
            continue
        assert tree[sensor]["compatible"] == f'"{name}"'
        assert cells(sensor, "reset-gpios") == (ref(T), reset, 1)
        assert cells(bus, "clock-frequency") == (400000,)
        for supply, rail, uv in {
            4: [("avdd", "0/ldo6", 2860000), ("dovdd", "2/ldo2", 1200000),
                ("dvdd", "0/ldo11", 1130000)],
            1: [("avdd", "0/ldo9", 2800000), ("dovdd", "0/ldo8", 1800000),
                ("afvdd", "0/ldo16", 2950000)],
            2: [("avdd", "0/ldo7", 2830000), ("dovdd", "0/ldo8", 1800000)],
        }[i]:
            provider = R + "regulators-" + rail
            assert live(provider) and cells(sensor, supply + "-supply") == (ref(provider),)
            for bound in ("min", "max"):
                assert cells(provider, f"regulator-{bound}-microvolt") == (uv,)
        assert cells(phy, "vdda-1p2-supply") == (ref(LABELS["l1d"]),)
        assert cells(phy, "vdda-0p9-supply") == (ref(LABELS[low]),)
        source = sensor + "/port/endpoint"
        receiver = phy + "/ports/port@0/endpoint"
        assert cells(source, "link-frequencies") == (0, hz)
        for endpoint in (source, receiver, sink):
            assert cells(endpoint, "data-lanes") == tuple(range(1, lanes + 1))
        for start, end in [(source, receiver), (phy + "/ports/port@1/endpoint", sink)]:
            assert cells(start, "remote-endpoint") == (ref(end),)
            assert cells(end, "remote-endpoint") == (ref(start),)
        if i == 4:
            assert cells(sensor, "clocks") == (ref(LABELS["cambistmclkcc"]), 10)
            assert cells(sensor, "power-domains") == (ref(LABELS["camcc"]), 5)
            assert cells(sensor, "assigned-clock-rates") == (24000000,)
            for device in (bus, sensor):
                assert tree[device]["pinctrl-names"] == '"default", "idle", "sleep", "init"'
                assert tree[device].get("pinctrl-3") == ""
        else:
            assert not live(bus[:-1] + str(1 - int(bus[-1])))
            cci, scl, sda = ("cci0-i2c1", 112, 111) if i == 1 else ("cci2-i2c0", 149, 108)
            for state, idx in (("default", 0), ("sleep", 1)):
                group = f"{T}/{cci}-{state}-state"
                assert cells(bus.rsplit("/", 1)[0], f"pinctrl-{idx}") == (ref(group),)
                for wire, gpio in (("scl", scl), ("sda", sda)):
                    pin = group + f"/{wire}-pins"
                    assert tree[pin]["pins"] == f'"gpio{gpio}"'
                    assert tree[pin]["function"] == f'"cci_i2c_{wire}"'
                    if idx:
                        assert "bias-disable" in tree[pin] and "bias-pull-up" not in tree[pin]
                    else:
                        assert cells(pin, "bias-pull-up") == (2200,) and "bias-disable" not in tree[pin]
                pmk = B + f"/pmic@0/gpio@b800/camera-mclk{i}" + ("-sleep" if idx else "") + "-state"
                assert cells(sensor, f"pinctrl-{idx}")[0] == ref(pmk)
                assert tree[pmk]["pins"] == f'"gpio{i}"' and tree[pmk]["function"] == '"func2"'
                assert ("bias-high-impedance" if idx else "output-enable") in tree[pmk]
            ctrl, pin = (B + "/pmic@3/gpio@8800", 7) if i == 1 else (T, 211)
            assert live(ctrl) and cells(sensor, "enable-gpios") == (ref(ctrl), pin, 0)
            assert cells(sensor, "clocks") == (ref(LABELS["rpmhcc"]), 17)
            assert cells(sensor, "dovdd-supply") == (ref(R + "regulators-0/ldo8"),)
            assert "flash-leds" not in tree[sensor]
            for pos in (1, 2):
                ls = pos if i == 1 else pos + 2
                assert cells(sensor, f"ls{pos}-supply") == (ref(R + f"regulators-0/ls{ls}"),)
    main = SENSORS[1][0]
    focus = profile in ("main-af", "joint", "joint-front")
    assert live(main + "/eeprom@50") == (profile == "main-cal" or focus)
    assert live(main + "/lens@c") == focus
    if focus:
        assert cells(main + "/camera@36", "lens-focus") == (ref(main + "/lens@c"),)
        assert cells(main + "/lens@c", "nvmem-cells") == (
            ref(main + "/eeprom@50/nvmem-layout/focus@71a"),)
    flash = B + "/pmic@1/led-controller@ee00"
    assert not live(flash)
    if 1 in phys or 2 in phys:
        pmic, led = B + "/pmic@1", flash + "/led-0"
        assert tree[flash]["status"] == tree[pmic]["status"] == '"disabled"'
        assert cells(pmic, "reg") == (1, 0) and cells(flash, "reg") == (0xee00,)
        assert tree[pmic]["compatible"] == '"qcom,pmh0101", "qcom,spmi-pmic"'
        assert tree[flash]["compatible"] == (
            '"honor,ylp-w00-flash-led", "qcom,pmh0101-flash-led", "qcom,spmi-flash-led"')
        assert [n for n in tree if n.startswith(flash + "/")] == [led]
        assert cells(led, "led-sources") == (1, 4)
        assert [cells(led, key) for key in (
            "led-max-microamp", "flash-max-microamp", "flash-max-timeout-us"
        )] == [(500000,), (2000000,), (1280000,)]
        assert set(tree[led]) <= {
            "function", "function-enumerator", "color", "phandle", "led-sources",
            "led-max-microamp", "flash-max-microamp", "flash-max-timeout-us",
        }


def compose(linux, base, out, profile):
    if sha256(base.read_bytes()).hexdigest() != BASE or out.exists():
        raise ValueError("expected d823e99a board input and unused output path")
    original = decompile(base)
    labels = "".join(f"{k}: &{{{v}}} {{}};\n" for k, v in LABELS.items()).encode()
    # The decompiled daily DTS has numeric GPIO handles, not source labels.
    # Verify GPIO and IRQ references on the assembled binary as in native-pm.
    blob = check_output(["dtc", "-q", "-I", "dts", "-O", "dtb", "-E", "graph_endpoint"],
                        input=original + labels + layer(linux.resolve(), profile))
    with TemporaryDirectory() as d:
        candidate = Path(d) / "board.dtb"
        candidate.write_bytes(blob)
        check_output(["dtc", "-q", "-I", "dtb", "-O", "dts", "-E", "gpios_property",
                      "-E", "interrupts_property", "-E", "graph_endpoint", candidate])
        verify(candidate, profile, original)
    with out.open("xb") as f:
        f.write(blob)
    print("PASS", profile, sha256(blob).hexdigest(), out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("linux", "base", "out"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("--standalone", type=Path, help="also verify this Kbuild DTB")
    args = parser.parse_args()
    if args.standalone:
        verify(args.standalone, args.profile)
    compose(args.linux, args.base, args.out, args.profile)
