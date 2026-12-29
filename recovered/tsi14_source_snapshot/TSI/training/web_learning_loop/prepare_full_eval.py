from pathlib import Path
w=Path('work/tsi-native-source');s=(w/'evaluate_joint_fresh.py').read_text(encoding='utf-8')
s=s.replace('from joint_source import JointSource','from full_text_source import restore_full_text\nimport sys\nsys.path.insert(0,r"C:/Users/jback/Downloads/a/AI-SI-TSI/TSI")')
s=s.replace("joint-v1", "full-text-v1")
s=s.replace("model = JointSource(Generator(**cp['config']))\nmodel.load_state_dict(cp['weights'])", "model = restore_full_text(cp)")
(w/'evaluate_full_text.py').write_text(s,encoding='utf-8')
