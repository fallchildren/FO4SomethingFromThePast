#!/usr/bin/env python3
"""Author the music tape using vanilla's Easy City Downs music-holotape pattern.

NOTE -> SCEN radio action -> SNDR -> PCM WAV. No voice actor, dialogue, FUZ,
scripted PlaySound fallback, or pre-applied distortion. Packaging never runs this.
"""
import argparse
import struct
from pathlib import Path
from fo4tools import espread, esptree, espwrite as W

PARENT = 0x000544F3  # Vanilla HolotapesQuest; remains available after our hunt ends.
OUTPUT = 0x00073265  # SOMDialogue2D_Holotape -> AudioEffectChainHolotape.
WAV = 'Sound/FX/fcNCR/courier-recording.wav'


def cstr(value): return value.encode('ascii') + b'\0'


def add(plugin, master):
    tree = esptree.load(plugin)
    base = len(tree.masters()) << 24
    note_id, scene_id, sound_id = (base | n for n in (0xC80, 0xC81, 0xC82))
    if tree.used_ids() & {note_id, scene_id, sound_id}:
        raise ValueError('Recording IDs already occupied; review rather than replace')
    needed = {0x00123867, 0x001221CB, 0x00121AC3}
    vanilla = {r.fid: r for r in espread.walk(Path(master).read_bytes()) if r.fid in needed}
    if set(vanilla) != needed: raise ValueError('Expected vanilla music-tape templates missing')
    note = W.Record('NOTE', note_id, vanilla[0x123867].subrecords(), form_version=131)
    note.set('EDID', cstr('fc_tape_recording'))
    note.set('FULL', cstr("A Courier's Recording"))
    note.set('SNAM', struct.pack('<I', scene_id))
    # One phase and one type-6 radio action, using the same action fields as
    # DN035HolotapeBugleMusic. HTID is the explicit sound; DATA has no dialogue.
    scene = W.Record('SCEN', scene_id, [
        ('EDID', cstr('fc_scene_recording')), ('FNAM', struct.pack('<I', 0x104)),
        ('HNAM', b''), ('NAM0', b'\0'), ('NEXT', b''), ('NEXT', b''),
        ('WNAM', struct.pack('<I', 0x15E)), ('HNAM', b''),
        ('ALID', struct.pack('<i', -2)), ('LNAM', bytes(4)), ('DNAM', bytes(4)),
        ('ANAM', struct.pack('<H', 6)), ('NAM0', b'\0'), ('ALID', struct.pack('<i', -2)),
        ('INAM', struct.pack('<I', 1)), ('SNAM', bytes(4)), ('ENAM', bytes(4)),
        ('DATA', bytes(4)), ('HTID', struct.pack('<I', sound_id)),
        ('DMAX', struct.pack('<I', OUTPUT)), ('ANAM', b''),
        ('PNAM', struct.pack('<I', PARENT)), ('INAM', struct.pack('<I', 1)),
        ('VNAM', struct.pack('<4I', 3, 3, 3, 3)), ('XNAM', bytes(4))], form_version=131)
    sound = W.Record('SNDR', sound_id, vanilla[0x121AC3].subrecords(), form_version=131)
    sound.set('EDID', cstr('fc_sound_recording'))
    sound.set('ANAM', cstr('Data\\' + WAV.replace('/', '\\')))
    sound.set('ONAM', struct.pack('<I', OUTPUT))
    tree.add_record(note)
    tree.add_record(sound)
    # SCEN is a quest child, not a free top-level record or an INFO topic.
    quest_group = tree.top_group('QUST')
    if quest_group is None: raise ValueError('Existing quest group missing')
    child = next((x for x in quest_group.items if isinstance(x, W.Group)
                  and x.group_type == 10 and x.label == struct.pack('<I', PARENT)), None)
    if child is None:
        child = W.Group(struct.pack('<I', PARENT), 10, 0, 0, [])
        quest_group.items.append(child)
    child.items.append(scene)
    tree.write(plugin)
    print('Added A Courier\'s Recording: NOTE C80 -> SCEN C81 -> SNDR C82')
    print('PCM music:', WAV, '; engine holotape distortion; no FUZ required')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plugin', default='Data/fallchildrens_ncr_armor_redux.esp')
    p.add_argument('--master', required=True, help='Fallout4.esm used only as an authoring reference')
    a = p.parse_args(); add(a.plugin, a.master)
