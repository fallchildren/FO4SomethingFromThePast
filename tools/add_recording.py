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


def configure_audio(tree, vanilla_music, vanilla_output):
    """Own the music-stack entry; leave the PCM and shared vanilla forms intact."""
    base = len(tree.masters()) << 24
    scene = tree.find('SCEN', base | 0xC81)
    sound = tree.find('SNDR', base | 0xC82)
    if (scene is None or sound is None or scene.edid != 'fc_scene_recording'
            or sound.edid != 'fc_sound_recording'):
        raise ValueError('Expected recording scene/sound missing')
    # The bugle template attenuates its asset by 12.78 dB. Our guitar needs no
    # extra descriptor attenuation; retain frequency, variance and priority.
    values = sound.get_payload('BNAM')
    if values is None or len(values) != 6: raise ValueError('Unexpected sound data')
    sound.set('BNAM', values[:4] + bytes(2))
    # Keep vanilla's holotape effect chain, but remove its additional 6.17 dB
    # attenuation only for this tape. Never override the shared output model.
    output_id = base | 0xC84
    existing_output = tree.find('SOPM', output_id)
    if output_id in tree.used_ids() and (existing_output is None or existing_output.edid != 'fc_output_recording'):
        raise ValueError('Recording output ID occupied by unrelated content')
    output = W.Record('SOPM', output_id, vanilla_output.subrecords(), form_version=131)
    output.set('EDID', cstr('fc_output_recording'))
    output.set('VNAM', struct.pack('<h', 0))
    if existing_output is None:
        tree.add_record(output)
    else:
        existing_output.subs = output.subs
    scene.set('DMAX', struct.pack('<I', output_id))
    sound.set('ONAM', struct.pack('<I', output_id))
    # A plain attached Scene script handles OnBegin/OnEnd, not scene fragments.
    name = b'fcNCR_RecordingScene'
    scene.set('VMAD', struct.pack('<4H', 6, 2, 1, len(name)) + name + bytes(3))
    music_id = base | 0xC83
    existing = tree.find('MUSC', music_id)
    if music_id in tree.used_ids() and (existing is None or existing.edid != 'fc_music_recording_blocker'):
        raise ValueError('Recording music ID occupied by unrelated content')
    music = W.Record('MUSC', music_id, vanilla_music.subrecords(), form_version=131)
    music.set('EDID', cstr('fc_music_recording_blocker'))
    if existing is None:
        tree.add_record(music)
    else:
        existing.subs = music.subs


def update_audio(plugin, master):
    tree = esptree.load(plugin)
    templates = {r.fid: r for r in espread.walk(Path(master).read_bytes()) if r.fid in (0x498D6, OUTPUT)}
    configure_audio(tree, templates[0x498D6], templates[OUTPUT])
    tree.write(plugin)
    print('Recording-owned zero-attenuation holotape output and scene-owned music suppression')


def add(plugin, master):
    tree = esptree.load(plugin)
    base = len(tree.masters()) << 24
    note_id, scene_id, sound_id = (base | n for n in (0xC80, 0xC81, 0xC82))
    if tree.used_ids() & {note_id, scene_id, sound_id, base | 0xC83, base | 0xC84}:
        raise ValueError('Recording IDs already occupied; review rather than replace')
    needed = {0x00123867, 0x001221CB, 0x00121AC3, 0x000498D6, OUTPUT}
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
    configure_audio(tree, vanilla[0x498D6], vanilla[OUTPUT])
    tree.write(plugin)
    print('Added A Courier\'s Recording: NOTE C80 -> SCEN C81 -> SNDR C82')
    print('PCM music:', WAV, '; engine holotape distortion; no FUZ required')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plugin', default='Data/fallchildrens_ncr_armor_redux.esp')
    p.add_argument('--master', required=True, help='Fallout4.esm used only as an authoring reference')
    p.add_argument('--update-audio', action='store_true', help='Update an existing recording without replacing its identities')
    a = p.parse_args()
    (update_audio if a.update_audio else add)(a.plugin, a.master)
