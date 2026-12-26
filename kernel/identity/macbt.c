// SPDX-License-Identifier: GPL-2.0-only
/* One volatile, root-only provider for the YLP-W00 Wireless10 kernel.
 * No UFS commands. No public parameter, address generation or persistent write.
 */
#include <crypto/akcipher.h>
#include <crypto/sha2.h>
#include <crypto/utils.h>
#include <linux/ctype.h>
#include <linux/firmware.h>
#include <linux/hex.h>
#include <linux/module.h>
#include <linux/nvmem-provider.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/slab.h>
#include <linux/unaligned.h>
#include <ufs/ufshcd.h>
#include <ufs/ufs_quirks.h>

struct macbt_record {
	u8 value[12];
	u8 signature[384];
	u8 length[3];
	u8 extra[16];
	u8 pubkey[398];
};

struct signed_input {
	u8 prefix[12];
	u8 value[12];
	u8 cid[32];
	u8 name[5];
	u8 extra[16];
};

static struct device *parent;
static struct nvmem_device *provider;
static u8 address[6];

/* ufshcd_create_device_id uses hex(SD_RAW) without its header, ending
 * in two zero padding bytes. Model names can contain hyphens.
 * ufs-honor.ko 0x4d8 and 0x11b0 select the Samsung low octets,
 * then date and manufacturer. ROR #16 swaps the final halfwords.
 */
static int macbt_cid(const char *id, u8 *out)
{
	const char *serial, *end, *date;
	int i;

	if (!id || strncmp(id, "01CE-", 5) || strlen(id) < 50)
		return -ENODATA;
	date = id + strlen(id) - 4;
	end = date - 6;
	if (date[-1] != '-' || *end != '-')
		return -EINVAL;
	serial = end;
	while (serial != id && serial[-1] != '-')
		serial--;
	if (serial <= id + 10 || end - serial != 52 || memcmp(end - 4, "0000", 4))
		return -EINVAL;
	for (i = 0; i < 52; i++)
		if (!isxdigit(serial[i]))
			return -EINVAL;
	for (i = 0; i < 12; i++) {
		out[2 * i] = tolower(serial[4 * i + 2]);
		out[2 * i + 1] = tolower(serial[4 * i + 3]);
	}
	for (i = 0; i < 4; i++) {
		if (!isxdigit(date[i]))
			return -EINVAL;
		out[24 + i] = tolower(date[i]);
	}
	memcpy(out + 28, "01ce", 4);
	return 0;
}

static int cached_cid(u8 *out)
{
	struct device *dev;
	struct ufs_hba *hba;
	int ret = -ENODEV;

	dev = bus_find_device_by_name(&platform_bus_type, NULL, "1d84000.ufs");
	if (!dev)
		return ret;
	device_lock(dev);
	if (!dev->driver || !of_device_is_compatible(dev->of_node, "qcom,kaanapali-ufshc"))
		goto done;
	hba = dev_get_drvdata(dev);
	if (!hba || hba->dev != dev)
		goto done;
	ret = -EBUSY;
	if (down_trylock(&hba->host_sem))
		goto done;
	if (hba->ufshcd_state == UFSHCD_STATE_OPERATIONAL &&
	    hba->dev_info.wmanufacturerid == UFS_VENDOR_SAMSUNG)
		ret = macbt_cid(hba->dev_info.device_id, out);
	up(&hba->host_sem);
done:
	device_unlock(dev);
	put_device(dev);
	return ret;
}

/* RFC 8017, EMSA-PSS-VERIFY for this single stock profile only.
 * 3071 bits, SHA-256, MGF1-SHA256, 32-byte salt. EM is scratch space.
 */
static int check_pss(u8 em[384], const u8 hash[32])
{
	u8 tmp[72] = {}, mask[32];
	const u8 *h = em + 351;
	int i, j;

	if (em[383] != 0xbc || (em[0] & 0x80))
		return -EBADMSG;
	memcpy(tmp, h, 32);
	for (i = 0; i < 351; i += 32) {
		put_unaligned_be32(i / 32, tmp + 32);
		sha256(tmp, 36, mask);
		for (j = 0; j < 32 && i + j < 351; j++)
			em[i + j] ^= mask[j];
	}
	em[0] &= 0x7f;
	if (memchr_inv(em, 0, 318) || em[318] != 1)
		return -EBADMSG;
	memset(tmp, 0, 8);
	memcpy(tmp + 8, hash, 32);
	memcpy(tmp + 40, em + 319, 32);
	sha256(tmp, sizeof(tmp), mask);
	memzero_explicit(tmp, sizeof(tmp));
	return crypto_memneq(mask, h, 32) ? -EKEYREJECTED : 0;
}

static int macbt_verify(const struct macbt_record *r, struct signed_input *msg)
{
	static const char key_id[] =
		"c36963f2168d9a57b2056fcbcd0608fadfe2a85dee62fccb4240a9ed94ee27e3";
	struct crypto_akcipher *rsa;
	u8 em[384], hash[32], pin[32];
	int ret;

	static_assert(sizeof(*r) == 813 && sizeof(*msg) == 77);
	if (memcmp(r->length, "16", 3))
		return -EBADMSG;
	sha256(r->pubkey, sizeof(r->pubkey), hash);
	if (hex2bin(pin, key_id, sizeof(pin)) || crypto_memneq(pin, hash, 32))
		return -ENOKEY;
	rsa = crypto_alloc_akcipher("rsa", 0, 0);
	if (IS_ERR(rsa))
		return PTR_ERR(rsa);
	ret = crypto_akcipher_set_pub_key(rsa, r->pubkey, sizeof(r->pubkey));
	if (!ret)
		ret = crypto_akcipher_sync_encrypt(rsa, r->signature, sizeof(r->signature),
						   em, sizeof(em));
	crypto_free_akcipher(rsa);
	if (ret)
		return ret;
	memcpy(msg->prefix, "0XEED6000024", 12);
	memcpy(msg->value, r->value, 12);
	memcpy(msg->name, "MACBT", 5);
	memcpy(msg->extra, r->extra, 16);
	sha256((const u8 *)msg, sizeof(*msg), hash);
	return check_pss(em, hash);
}

static int read_macbt(void *priv, unsigned int off, void *dst, size_t len)
{
	if (off || len != sizeof(address))
		return -EINVAL;
	memcpy(dst, address, len);
	return 0;
}

static int __init macbt_init(void)
{
	struct nvmem_config cfg = {
		.name = "ylp-macbt", .id = NVMEM_DEVID_NONE, .owner = THIS_MODULE,
		.size = sizeof(address), .word_size = 1, .stride = 1,
		.read_only = true, .root_only = true, .reg_read = read_macbt,
	};
	struct macbt_record *record __free(kfree_sensitive) = NULL;
	const struct firmware *fw;
	struct signed_input msg = {};
	const char *step = "input";
	int ret, i;

	if (!of_machine_is_compatible("honor,ylp-w00"))
		return -ENODEV;
	record = kmalloc_obj(*record);
	if (!record)
		return -ENOMEM;
	parent = root_device_register("ylp-macbt-ram");
	if (IS_ERR(parent))
		return PTR_ERR(parent);
	/* The staging file is removed on return and cannot be reloaded for PM. */
	ret = request_firmware_into_buf(&fw, "qca/ylp-macbt.bin", parent,
					record, sizeof(*record));
	if (ret)
		goto drop;
	ret = -EINVAL;
	if (fw->size != sizeof(*record))
		goto release;
	for (i = 0; i < sizeof(record->value); i++)
		if (!isxdigit(record->value[i]) || islower(record->value[i]))
			goto release;
	step = "cached-cid";
	ret = cached_cid(msg.cid);
	if (ret)
		goto release;
	step = "signature";
	ret = macbt_verify(record, &msg);
	if (ret)
		goto release;
	step = "public";
	ret = -EADDRNOTAVAIL;
	if (hex2bin(address, record->value, sizeof(address)) ||
	    (address[0] & 3) || !memchr_inv(address, 0, sizeof(address)))
		goto release;
	step = "provider";
	cfg.dev = parent;
	provider = nvmem_register(&cfg);
	ret = PTR_ERR_OR_ZERO(provider);
release:
	memzero_explicit(&msg, sizeof(msg));
	release_firmware(fw);
	if (!ret) {
		pr_info("ylp_macbt: cached CID and OEM PSS verified\n");
		return 0;
	}
drop:
	pr_err("ylp_macbt: stage=%s rc=%d\n", step, ret);
	memzero_explicit(address, sizeof(address));
	root_device_unregister(parent);
	return ret;
}
module_init(macbt_init);

static void __exit macbt_exit(void)
{
	nvmem_unregister(provider);
	root_device_unregister(parent);
	memzero_explicit(address, sizeof(address));
}
module_exit(macbt_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("YLP-W00 authenticated volatile MACBT provider");
