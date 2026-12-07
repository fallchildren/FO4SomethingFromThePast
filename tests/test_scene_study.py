import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
try:
    import numpy as np
    from PIL import Image
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
    import analyze_scene_study as study
    AVAILABLE=True
except ImportError:
    AVAILABLE=False


@unittest.skipUnless(AVAILABLE,'developer study requires Pillow/numpy')
class SceneStudy(unittest.TestCase):
    def dds(self,path,fmt,payload,width=1,height=1):
        header=[0]*37
        header[0]=0x20534444;header[1]=124;header[2]=0x100f;header[3]=height;header[4]=width
        header[19]=32;header[20]=4;header[21]=0x30315844;header[27]=0x1000
        header[32]=fmt;header[33]=3;header[35]=1
        path.write_bytes(struct.pack('<37I',*header)+payload)

    def test_packed_hdr_decode(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'hdr.dds'
            # Unsigned mini-floats: exponent 15, mantissa 0 means 1.0.
            self.dds(path,26,struct.pack('<I',(15<<6)|((15<<6)<<11)|((15<<5)<<22)))
            value,fmt=study.read_dds(path)
            self.assertEqual(fmt,26)
            np.testing.assert_array_equal(value,[[[1,1,1,1]]])
            self.dds(path,26,b'')
            with self.assertRaises(ValueError):study.read_dds(path)

    def test_alpha_and_composition_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'capture';root.mkdir();out=Path(tmp)/'analysis'
            with self.assertRaises(ValueError):study.analyze(root,out)
            (root/'complete.txt').write_text('complete')
            (root/'scene.json').write_text(json.dumps({'linear':True}))
            self.dds(root/'scene.dds',2,struct.pack('<4f',.1,.1,.1,1))
            self.dds(root/'layer-0.dds',2,struct.pack('<4f',.02,.02,.02,.2))
            (root/'layer-0.json').write_text(json.dumps({'texture':'example.dds'}))
            q=np.zeros(72,dtype='<f4');q[12]=1;q[68]=1.75;q[11]=.7
            (root/'layer-0.constants').write_bytes(q.tobytes())
            report=study.analyze(root,out)
            self.assertEqual(report['layers'][0]['minimumCoverage'],.75)
            self.assertAlmostEqual(report['layers'][0]['activeAlpha'][2],.2,places=6)
            self.assertAlmostEqual(report['layers'][0]['activeAbsoluteDelta'][2],0,places=6)
            self.assertTrue((out/'combined-reference.png').is_file())
            with self.assertRaises(ValueError):study.analyze(root,out)


if __name__=='__main__':unittest.main()
