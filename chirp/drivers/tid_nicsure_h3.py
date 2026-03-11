import logging
import struct
from typing import Any, cast

from chirp import chirp_common, directory, memmap, errors
from chirp.settings import RadioSettings
from chirp.settings import RadioSetting, RadioSettingGroup
from chirp.settings import RadioSettingValueBoolean, RadioSettingValueFloat
from chirp.settings import RadioSettingValueInteger
from chirp.settings import RadioSettingValueList, RadioSettingValueString


LOG = logging.getLogger(__name__)

MEM_SIZE = 0x2000
BLOCK_SIZE = 32
CHANNEL_COUNT = 198
CHANNEL_BASE = 0x40
CHANNEL_STRIDE = 0x20
NAME_OFFSET = 0x14
NAME_LENGTH = 12
VHF_POWER_TABLE = 0x1E00
UHF_POWER_TABLE = 0x1F00
PLAN_BASE = 0x1A00
PLAN_SIG = 42093
PLAN_ROWS = 20
PLAN_ROW_SIZE = 10

POWER_LEVELS = [
    chirp_common.PowerLevel("Low", watts=1),
    chirp_common.PowerLevel("High", watts=5),
]

MODES = ["FM", "NFM", "AM", "USB"]
PTTID_VALUES = ["Off", "BOT", "EOT", "Both"]
VALID_CHARS = chirp_common.CHARSET_ASCII
SETTINGS_BASE = 0x1900

AF_FILTER_OPTIONS = [
    "All",
    "Hi-Pass + Lo-Pass",
    "Hi-Pass + De-emf",
    "Hi-Pass Only",
    "Lo-Pass + De-emf",
    "Lo-Pass Only",
    "De-emphasis Only",
    "None",
    "FSK Mode",
]

IF_OPTIONS = ["8.46", "7.25", "6.35", "5.64", "5.08", "4.62", "4.23"]
SBAR_STYLE_OPTIONS = ["Segment", "Stepped", "Solid"]
PTT_OPTIONS = ["Dual", "Single", "Hybrid"]
PIN_OPTIONS = ["Off", "Unlock", "Power On"]
TONE_OPTIONS = ["Off", "On"]
KEYTONE_OPTIONS = ["Off", "On", "Differential", "Voice"]
BATT_OPTIONS = ["Off", "Icon", "Percent", "Voltage"]
STE_OPTIONS = ["Off", "RX", "TX", "Both"]
ALLSTAR_OPTIONS = ["Off", "COS", "USB", "Inverted COS"]
PLAN_MODULATION_OPTIONS = [
    "Ignore",
    "FM",
    "AM",
    "USB",
    "Enforce FM",
    "Enforce AM",
    "Enforce USB",
    "Enforce None",
]
PLAN_BANDWIDTH_OPTIONS = [
    "Ignore",
    "Wide",
    "Narrow",
    "Enforce Wide",
    "Enforce Narrow",
    "FM Tuner",
]

BOOL_SETTINGS = [
    (3, "dual_watch", "Dual Watch"),
    (13, "tx_mod_meter", "TX Mod Meter"),
    (71, "bluetooth_enabled", "Bluetooth Enabled"),
    (88, "noise_gate", "Noise Gate"),
    (91, "disable_fm_tuner", "Disable FM Tuner"),
    (95, "lcd_inverted", "LCD Inverted"),
    (98, "persistent_sbar", "Persistent S-Bar"),
    (100, "dualwatch_vfo_lock", "DualWatch VFO Lock"),
    (103, "show_xmit_current", "Show Xmit Current"),
]

INTEGER_SETTINGS = [
    (2, "squelch", "Squelch (0=Off)", 0, 9),
    (14, "mic_gain", "Mic Gain", 0, 31),
    (25, "lcd_brightness", "LCD Brightness", 0, 35),
    (26, "lcd_timeout", "LCD Timeout (Seconds, 0=Off)", 0, 250),
    (27, "breathe", "Breathe (Seconds, 0=Off)", 0, 30),
    (29, "lcd_gamma", "LCD Gamma", 0, 3),
    (75, "rf_gain", "RF Gain (0=AGC)", 0, 41),
    (77, "squelch_noise_level", "Squelch Noise Level", 15, 55),
    (82, "vox_level", "VOX Level (0=Off)", 0, 15),
    (85, "tx_timeout", "TX Timeout (Seconds, 0=Off)", 0, 250),
    (86, "lcd_dim", "LCD Dim (0=Off)", 0, 14),
    (87, "dtmf_speed", "DTMF Speed", 0, 20),
    (89, "scan_update", "Scan Update (1/10 Seconds, 0=Off)", 0, 50),
    (101, "dualwatch_start_delay", "DualWatch Start Delay (seconds)", 1, 30),
    (102, "squelch_tone_deviation", "Squelch Tone Deviation", 0, 127),
    (104, "agc_table_0", "AGC Table 0", 1, 42),
    (105, "agc_table_1", "AGC Table 1", 1, 42),
    (106, "agc_table_2", "AGC Table 2", 1, 42),
    (107, "agc_table_3", "AGC Table 3", 1, 42),
    (108, "rfi_compensation", "RFi Compensation (0=Off)", 0, 30),
]

OPTION_SETTINGS = [
    (12, "ptt_mode", "PTT Mode", PTT_OPTIONS),
    (17, "battery_style", "Battery Style", BATT_OPTIONS),
    (24, "tone_monitor", "Tone Monitor", TONE_OPTIONS),
    (73, "key_tones", "Key Tones", KEYTONE_OPTIONS),
    (74, "squelch_tail_elim", "SquelchTail Elim", STE_OPTIONS),
    (76, "sbar_style", "S-Bar Style", SBAR_STYLE_OPTIONS),
    (90, "allstar_support", "AllStarLink Support", ALLSTAR_OPTIONS),
    (94, "pin_action", "PIN Action", PIN_OPTIONS),
    (96, "af_filters", "AF Filters", AF_FILTER_OPTIONS),
    (97, "if_khz", "IF (kHz)", IF_OPTIONS),
]

WORD_FLOAT_SETTINGS = [
    (6, "step_khz", "Step (kHz)", 0.01, 500.0, 0.01, 2),
    (8, "rx_filter_trans", "RX Filter Trans (MHz)", 15.0, 40.0, 0.1, 1),
    (10, "tx_filter_trans", "TX Filter Trans (MHz)", 15.0, 40.0, 0.1, 1),
    (18, "scan_range", "Scan Range (MHz)", 0.01, 600.0, 0.01, 2),
    (20, "scan_persist", "Scan Persist (Seconds)", 0.0, 20.0, 0.1, 1),
    (30, "repeater_tone_hz", "Repeater Tone (Hz)", 100.0, 4000.0, 1.0, 0),
    (83, "vox_tail", "VOX Tail (Seconds)", 0.5, 5.0, 0.1, 1),
    (92, "pin", "PIN", 1000.0, 9999.0, 1.0, 0),
]

BYTE_FLOAT_SETTINGS = [
    (15, "tx_deviation", "TX Deviation", 0.0, 99.0, 1.0, 0),
    (22, "scan_resume", "Scan Resume (Seconds)", 0.0, 250.0, 1.0, 0),
    (23, "ultrascan", "Ultrascan (0=Off)", 0.0, 20.0, 1.0, 0),
    (28, "dtmf_deviation", "DTMF Deviation", 0.0, 127.0, 1.0, 0),
    (72, "power_save", "Power Save (0=Off)", 0.0, 20.0, 1.0, 0),
]

BOOL_SETTING_MAP = {item[1]: item for item in BOOL_SETTINGS}
INTEGER_SETTING_MAP = {item[1]: item for item in INTEGER_SETTINGS}
OPTION_SETTING_MAP = {item[1]: item for item in OPTION_SETTINGS}
BYTE_FLOAT_SETTING_MAP = {item[1]: item for item in BYTE_FLOAT_SETTINGS}
WORD_FLOAT_SETTING_MAP = {item[1]: item for item in WORD_FLOAT_SETTINGS}


def _checksum(data):
    return sum(data) & 0xFF


def _read_exact(pipe, count):
    data = pipe.read(count)
    if len(data) != count:
        raise errors.RadioError("Timed out waiting for radio response")
    return data


def _read_until(pipe, target, max_bytes):
    for _ in range(max_bytes):
        data = pipe.read(1)
        if data == target:
            return data
    raise errors.RadioError("Timed out waiting for expected radio response")


def _enter_program_mode(pipe):
    disable = b"\x01\x01\x01\x01\x01\x01\x01\x01\x01\x4B\x45"
    for _ in range(5):
        pipe.write(disable)
        deadline_reads = 8
        for _ in range(deadline_reads):
            try:
                data = pipe.read(1)
            except Exception:
                data = b""
            if data == b"\x45":
                return
    raise errors.RadioError("Radio did not enter programming mode")


def _download(radio):
    _enter_program_mode(radio.pipe)
    status = chirp_common.Status()
    status.cur = 0
    status.max = MEM_SIZE // BLOCK_SIZE
    status.msg = "Cloning from radio"
    data = bytearray()

    for block in range(MEM_SIZE // BLOCK_SIZE):
        radio.pipe.write(bytes([0x30, block]))
        _read_until(radio.pipe, b"\x30", 64)
        payload = _read_exact(radio.pipe, 32)
        checksum = _read_exact(radio.pipe, 1)[0]
        if checksum != _checksum(payload):
            raise errors.RadioError("Checksum mismatch while reading")
        data.extend(payload)
        status.cur = block + 1
        radio.status_fn(status)

    try:
        radio.pipe.write(b"\x46")
        radio.pipe.read(1)
    except Exception:
        pass

    return bytes(data)


def _upload(radio):
    _enter_program_mode(radio.pipe)
    image = radio._mmap.get_packed()
    if len(image) != MEM_SIZE:
        raise errors.RadioError("Image size is invalid")

    status = chirp_common.Status()
    status.cur = 0
    status.max = MEM_SIZE // BLOCK_SIZE
    status.msg = "Uploading to radio"

    for block in range(MEM_SIZE // BLOCK_SIZE):
        payload = image[block * BLOCK_SIZE:(block + 1) * BLOCK_SIZE]
        frame = bytes([0x31, block]) + payload + bytes([_checksum(payload)])
        radio.pipe.write(frame)
        ack = _read_until(radio.pipe, b"\x31", 64)
        status.cur = block + 1
        radio.status_fn(status)

    radio.pipe.write(b"\x49")


@directory.register
class TIDH3NicSure(chirp_common.CloneModeRadio,
                   chirp_common.ExperimentalRadio):
    VENDOR = "TIDRADIO"
    MODEL = "H3 (NicSure FW)"
    BAUD_RATE = 38400
    FORMATS = [directory.register_format("NicSure H3 image", "*.nfw")]

    @classmethod
    def get_prompts(cls):
        rp = chirp_common.RadioPrompts()
        setattr(rp, "experimental", (
            "This driver targets the NicSure firmware variant of the H3. "
            "Use with care and save a backup image before editing."
        ))
        setattr(rp, "pre_download", (
            "1. Connect the radio with a serial cable.\n"
            "2. Power the radio on normally.\n"
            "3. Click OK to download the image from the radio.\n"))
        setattr(rp, "pre_upload", (
            "1. Connect the radio with a serial cable.\n"
            "2. Power the radio on normally.\n"
            "3. Click OK to upload the image to the radio.\n"))
        return rp

    @classmethod
    def match_model(cls, filedata, filename):
        if len(filedata) != MEM_SIZE:
            return False

        has_version = struct.unpack(">H", filedata[0x1A00:0x1A02])[0] == PLAN_SIG
        has_channel_space = filedata[CHANNEL_BASE + 16:CHANNEL_BASE + 20] == b"\xFF\xFF\xFF\xFF"
        if filename.lower().endswith(".nfw"):
            return has_version or has_channel_space

        return has_version and has_channel_space

    def get_features(self):
        rf = chirp_common.RadioFeatures()
        rf.has_bank = False
        rf.has_name = True
        rf.has_offset = True
        rf.has_mode = True
        rf.has_dtcs = True
        rf.has_rx_dtcs = True
        rf.has_dtcs_polarity = True
        rf.has_ctone = True
        rf.has_cross = True
        rf.has_tuning_step = False
        rf.has_variable_power = False
        rf.valid_tmodes = ["", "Tone", "TSQL", "DTCS", "Cross"]
        rf.valid_cross_modes = [
            "Tone->Tone", "Tone->DTCS", "DTCS->Tone",
            "->Tone", "->DTCS", "DTCS->", "DTCS->DTCS",
        ]
        rf.valid_duplexes = ["", "+", "-", "split"]
        rf.can_odd_split = True
        rf.valid_skips = [""]
        rf.valid_characters = VALID_CHARS
        rf.valid_name_length = NAME_LENGTH
        rf.valid_modes = MODES
        rf.valid_power_levels = POWER_LEVELS
        rf.valid_bands = [(18000000, 1300000000)]
        rf.memory_bounds = (1, CHANNEL_COUNT)
        rf.has_settings = True
        return rf

    def sync_in(self):
        try:
            self._mmap = memmap.MemoryMapBytes(_download(self))
        except errors.RadioError:
            raise
        except Exception as e:
            LOG.exception("Unexpected download error")
            raise errors.RadioError("Failed to communicate with radio: %s" % e)

    def sync_out(self):
        try:
            _upload(self)
        except errors.RadioError:
            raise
        except Exception as e:
            LOG.exception("Unexpected upload error")
            raise errors.RadioError("Failed to communicate with radio: %s" % e)

    def get_raw_memory(self, number):
        start = self._slot_offset(number)
        return repr(self._mmap[start:start + CHANNEL_STRIDE])

    def get_settings(self):  # type: ignore[override]
        basic = RadioSettingGroup("basic", "Basic")
        bandplan = RadioSettingGroup("bandplan", "Band Plan")

        for address, name, label in BOOL_SETTINGS:
            basic.append(RadioSetting(
                name,
                label,
                RadioSettingValueBoolean(bool(self._get_setting_byte(address)))))

        for address, name, label, options in OPTION_SETTINGS:
            basic.append(RadioSetting(
                name,
                label,
                RadioSettingValueList(options,
                                      current_index=min(self._get_setting_byte(address), len(options) - 1))))

        for address, name, label, minval, maxval in INTEGER_SETTINGS:
            basic.append(RadioSetting(
                name,
                label,
                RadioSettingValueInteger(minval, maxval, self._get_setting_byte(address))))

        for address, name, label, minval, maxval, resolution, precision in BYTE_FLOAT_SETTINGS:
            basic.append(RadioSetting(
                name,
                label,
                RadioSettingValueFloat(minval, maxval,
                                       self._get_scaled_setting(address, resolution),
                                       resolution=resolution,
                                       precision=precision)))

        for address, name, label, minval, maxval, resolution, precision in WORD_FLOAT_SETTINGS:
            basic.append(RadioSetting(
                name,
                label,
                RadioSettingValueFloat(minval, maxval,
                                       self._get_scaled_word_setting(address, resolution),
                                       resolution=resolution,
                                       precision=precision)))

        self._init_plan_block()
        for row in range(PLAN_ROWS):
            plan = self._get_plan_row(row)
            rowgroup = RadioSettingGroup(f"bandplan_{row + 1}", f"Row {row + 1}")
            rowgroup.append(RadioSetting(
                f"bandplan_{row + 1}.start_freq",
                "Start Frequency",
                RadioSettingValueFloat(0.0, 1300.0, plan["start_freq"],
                                       resolution=0.00001, precision=5)))
            rowgroup.append(RadioSetting(
                f"bandplan_{row + 1}.end_freq",
                "End Frequency",
                RadioSettingValueFloat(0.0, 1300.0, plan["end_freq"],
                                       resolution=0.00001, precision=5)))
            rowgroup.append(RadioSetting(
                f"bandplan_{row + 1}.tx_allowed",
                "TX Allowed",
                RadioSettingValueBoolean(plan["tx_allowed"])))
            rowgroup.append(RadioSetting(
                f"bandplan_{row + 1}.modulation",
                "Modulation",
                RadioSettingValueList(PLAN_MODULATION_OPTIONS,
                                      current_index=plan["modulation"])))
            rowgroup.append(RadioSetting(
                f"bandplan_{row + 1}.bandwidth",
                "Bandwidth",
                RadioSettingValueList(PLAN_BANDWIDTH_OPTIONS,
                                      current_index=plan["bandwidth"])))
            rowgroup.append(RadioSetting(
                f"bandplan_{row + 1}.wrap",
                "Wrap",
                RadioSettingValueBoolean(plan["wrap"])))
            rowgroup.append(RadioSetting(
                f"bandplan_{row + 1}.max_power",
                "Max Power",
                RadioSettingValueInteger(0, 255, plan["max_power"])))
            bandplan.append(rowgroup)

        return cast(Any, RadioSettings(basic, bandplan))

    def set_settings(self, settings):
        for element in settings:
            if not isinstance(element, RadioSetting):
                self.set_settings(element)
                continue

            setting_name = element.get_name()
            if setting_name.startswith("bandplan_"):
                self._set_bandplan_setting(setting_name, element)
                continue

            bool_match = BOOL_SETTING_MAP.get(setting_name)
            if bool_match:
                self._set_setting_byte(bool_match[0], 1 if bool(element.value) else 0)
                continue

            int_match = INTEGER_SETTING_MAP.get(setting_name)
            if int_match:
                self._set_setting_byte(int_match[0], int(cast(Any, element.value)))
                continue

            option_match = OPTION_SETTING_MAP.get(setting_name)
            if option_match:
                options = option_match[3]
                self._set_setting_byte(option_match[0], options.index(str(element.value)))
                continue

            float_match = BYTE_FLOAT_SETTING_MAP.get(setting_name)
            if float_match:
                self._set_scaled_setting(float_match[0], float(cast(Any, element.value)), float_match[5])
                continue

            word_float_match = WORD_FLOAT_SETTING_MAP.get(setting_name)
            if word_float_match:
                self._set_scaled_word_setting(word_float_match[0], float(cast(Any, element.value)), word_float_match[5])
                continue

    def get_memory(self, number):
        start = self._slot_offset(number)
        mem = chirp_common.Memory()
        mem.number = int(number)

        rx = self._get_freq(start)
        if rx < 18000000 or rx > 1300000000:
            mem.empty = True
            return mem

        tx = self._get_freq(start + 4)
        mem.freq = rx
        mem.name = self._get_name(start)
        mem.mode = self._decode_mode(self._get_byte(start + 15))
        mem.power = self._decode_power(self._get_byte(start + 12), tx)
        chirp_common.split_tone_decode(
            mem,
            self._decode_tone(self._get_u16(start + 10)),
            self._decode_tone(self._get_u16(start + 8)),
        )

        if tx == rx:
            mem.duplex = ""
            mem.offset = 0
        else:
            mem.duplex = "split"
            mem.offset = tx

        extra = RadioSettingGroup("Extra", "extra")
        extra.append(RadioSetting(
            "groups", "Groups",
            RadioSettingValueString(0, 4, self._decode_groups(start), False)))
        extra.append(RadioSetting(
            "pttid", "PTT ID",
            RadioSettingValueList(PTTID_VALUES,
                                  current_index=(self._get_byte(start + 15) >> 4) & 0x03)))
        extra.append(RadioSetting(
            "busylock", "Busy Lock",
            RadioSettingValueBoolean(bool(self._get_byte(start + 15) & 0x80))))
        extra.append(RadioSetting(
            "reverse", "Reverse",
            RadioSettingValueBoolean(bool(self._get_byte(start + 15) & 0x40))))
        extra.append(RadioSetting(
            "power_pwm", "Power PWM",
            RadioSettingValueInteger(0, 255, self._get_byte(start + 12))))
        mem.extra = cast(list, extra)
        return mem

    def set_memory(self, memory):
        start = self._slot_offset(memory.number)
        if memory.empty:
            self._set_bytes(start, b"\xFF" * CHANNEL_STRIDE)
            return

        self._set_freq(start, memory.freq)
        txfreq = memory.freq
        if memory.duplex == "split":
            txfreq = memory.offset
        elif memory.duplex == "+":
            txfreq = memory.freq + memory.offset
        elif memory.duplex == "-":
            txfreq = memory.freq - memory.offset
        self._set_freq(start + 4, txfreq)

        txmode, rxmode = chirp_common.split_tone_encode(memory)
        self._set_u16(start + 8, self._encode_tone(*rxmode))
        self._set_u16(start + 10, self._encode_tone(*txmode))

        mode_bits = self._encode_mode(memory.mode)
        b15 = self._get_byte(start + 15) & 0xF0
        b15 &= 0xF8
        b15 |= mode_bits
        self._set_byte(start + 15, b15)

        self._set_byte(start + 12, self._encode_power(memory.power))
        self._set_name(start, memory.name)

        if memory.extra:
            for setting in memory.extra:
                name = setting.get_name()
                if name == "groups":
                    self._encode_groups(start, str(setting.value))
                elif name == "pttid":
                    idx = PTTID_VALUES.index(str(setting.value))
                    self._set_byte(start + 15, (self._get_byte(start + 15) & 0xCF) | (idx << 4))
                elif name == "busylock":
                    self._set_byte(start + 15, (self._get_byte(start + 15) | 0x80) if setting.value else (self._get_byte(start + 15) & 0x7F))
                elif name == "reverse":
                    self._set_byte(start + 15, (self._get_byte(start + 15) | 0x40) if setting.value else (self._get_byte(start + 15) & 0xBF))
                elif name == "power_pwm":
                    self._set_byte(start + 12, int(setting.value) & 0xFF)

    def _slot_offset(self, number):
        return CHANNEL_BASE + ((number - 1) * CHANNEL_STRIDE)

    def _plan_offset(self, row):
        return PLAN_BASE + 2 + (row * PLAN_ROW_SIZE)

    def _init_plan_block(self):
        if self._get_u16(PLAN_BASE) != PLAN_SIG:
            self._set_u16(PLAN_BASE, PLAN_SIG)

    def _get_plan_row(self, row):
        offset = self._plan_offset(row)
        flags = self._get_byte(offset + 9)
        return {
            "start_freq": self._get_u32(offset) / 100000.0,
            "end_freq": self._get_u32(offset + 4) / 100000.0,
            "max_power": self._get_byte(offset + 8),
            "tx_allowed": bool(flags & 0x01),
            "wrap": bool(flags & 0x02),
            "modulation": (flags >> 2) & 0x07,
            "bandwidth": (flags >> 5) & 0x07,
        }

    def _set_plan_row(self, row, plan):
        offset = self._plan_offset(row)
        self._set_u32(offset, int(round(plan["start_freq"] * 100000.0)))
        self._set_u32(offset + 4, int(round(plan["end_freq"] * 100000.0)))
        self._set_byte(offset + 8, int(plan["max_power"]) & 0xFF)
        flags = 0
        if plan["tx_allowed"]:
            flags |= 0x01
        if plan["wrap"]:
            flags |= 0x02
        flags |= (int(plan["modulation"]) & 0x07) << 2
        flags |= (int(plan["bandwidth"]) & 0x07) << 5
        self._set_byte(offset + 9, flags)

    def _set_bandplan_setting(self, name, element):
        row_name, field = name.split(".", 1)
        row = int(row_name.split("_")[1]) - 1
        plan = self._get_plan_row(row)
        value = cast(Any, element.value)

        if field == "start_freq":
            plan[field] = float(value)
        elif field == "end_freq":
            plan[field] = float(value)
        elif field == "tx_allowed":
            plan[field] = bool(value)
        elif field == "wrap":
            plan[field] = bool(value)
        elif field == "max_power":
            plan[field] = int(value)
        elif field == "modulation":
            plan[field] = PLAN_MODULATION_OPTIONS.index(str(value))
        elif field == "bandwidth":
            plan[field] = PLAN_BANDWIDTH_OPTIONS.index(str(value))

        self._set_plan_row(row, plan)

    def _get_setting_byte(self, address):
        return self._get_byte(SETTINGS_BASE + address)

    def _set_setting_byte(self, address, value):
        self._set_byte(SETTINGS_BASE + address, value)

    def _get_scaled_setting(self, address, resolution):
        return self._get_setting_byte(address) * resolution

    def _set_scaled_setting(self, address, value, resolution):
        self._set_setting_byte(address, int(round(value / resolution)))

    def _get_scaled_word_setting(self, address, resolution):
        return self._get_setting_word(address) * resolution

    def _set_scaled_word_setting(self, address, value, resolution):
        self._set_setting_word(address, int(round(value / resolution)))

    def _get_setting_word(self, address):
        return self._get_u16(SETTINGS_BASE + address)

    def _set_setting_word(self, address, value):
        self._set_u16(SETTINGS_BASE + address, value & 0xFFFF)

    def _get_byte(self, offset):
        return self._mmap[offset][0]

    def _set_byte(self, offset, value):
        self._mmap[offset] = value & 0xFF

    def _set_bytes(self, offset, value):
        self._mmap.set(offset, value)

    def _get_freq(self, offset):
        return struct.unpack(">I", self._mmap[offset:offset + 4])[0] * 10

    def _get_u32(self, offset):
        return struct.unpack(">I", self._mmap[offset:offset + 4])[0]

    def _set_freq(self, offset, value):
        self._set_bytes(offset, struct.pack(">I", int(value // 10)))

    def _set_u32(self, offset, value):
        self._set_bytes(offset, struct.pack(">I", value & 0xFFFFFFFF))

    def _get_u16(self, offset):
        return struct.unpack(">H", self._mmap[offset:offset + 2])[0]

    def _set_u16(self, offset, value):
        self._set_bytes(offset, struct.pack(">H", value))

    def _get_name(self, start):
        return self._mmap[start + NAME_OFFSET:start + NAME_OFFSET + NAME_LENGTH].split(b"\x00", 1)[0].decode("ascii", errors="ignore").strip()

    def _set_name(self, start, name):
        name = (name or "").strip()[:NAME_LENGTH]
        self._set_bytes(start + NAME_OFFSET, name.encode("ascii", errors="ignore").ljust(NAME_LENGTH, b"\x00"))

    def _decode_tone(self, raw):
        if raw == 0 or raw == 0xFFFF:
            return '', None, None
        if raw < 0x8000:
            return 'Tone', raw / 10.0, None
        code = int(format(raw & 0x3FFF, 'o'))
        pol = 'R' if raw & 0x4000 else 'N'
        return 'DTCS', code, pol

    def _encode_tone(self, mode, value, pol):
        if not mode:
            return 0
        if mode == 'Tone':
            return int(round(float(value) * 10))
        if mode == 'DTCS':
            base = int(str(int(value)), 8)
            return 0xC000 | base if pol == 'R' else 0x8000 | base
        raise errors.InvalidDataError("Unsupported tone mode %s" % mode)

    def _decode_groups(self, start):
        b13 = self._get_byte(start + 13)
        b14 = self._get_byte(start + 14)
        chars = []
        for nibble in (b14 & 0x0F, (b14 >> 4) & 0x0F, b13 & 0x0F, (b13 >> 4) & 0x0F):
            if 1 <= nibble <= 15:
                chars.append(chr(nibble + 64))
        return ''.join(sorted(set(chars)))

    def _encode_groups(self, start, groups):
        groups = ''.join(sorted(set(c for c in groups.upper() if 'A' <= c <= 'O')))[::-1][:4].ljust(4, '0')
        b13 = 0
        b14 = 0
        for index, ch in enumerate(groups):
            if ch == '0':
                continue
            nibble = (ord(ch) - 64) & 0x0F
            if index % 2 == 0:
                nibble <<= 4
            if index < 2:
                b13 |= nibble
            else:
                b14 |= nibble
        self._set_byte(start + 13, b13)
        self._set_byte(start + 14, b14)

    def _decode_mode(self, b15):
        mod = (b15 >> 1) & 0x03
        narrow = bool(b15 & 0x01)
        if mod == 1:
            return "NFM" if narrow else "FM"
        if mod == 2:
            return "AM"
        if mod == 3:
            return "USB"
        return "FM"

    def _encode_mode(self, mode):
        mode = (mode or "FM").upper()
        if mode == "NFM":
            return 0x03
        if mode == "FM":
            return 0x02
        if mode == "AM":
            return 0x04
        if mode == "USB":
            return 0x06
        raise errors.InvalidDataError("Unsupported mode %s" % mode)

    def _decode_power(self, pwm, txfreq):
        if pwm == 0:
            return None
        table = VHF_POWER_TABLE if txfreq < 300000000 else UHF_POWER_TABLE
        watts = self._get_byte(table + pwm) / 10.0
        return POWER_LEVELS[0] if watts < 3.0 else POWER_LEVELS[1]

    def _encode_power(self, level):
        if level is None:
            return 0
        return 0x33 if 'Low' in str(level) else 0xFF
