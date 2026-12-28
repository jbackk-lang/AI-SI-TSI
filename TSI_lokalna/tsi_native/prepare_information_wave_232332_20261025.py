from pathlib import Path
W=Path(__file__).resolve().parent
script=(W/'run_information_wave_20261025.py').read_text(encoding='utf-8')
script=script.replace("R=W/'information-wave-20261025-v1'","R=W/'information-wave-232332-20261025-v1'")
script=script.replace('2-3-2-3-3 information blocks','2-3-2-3-3-2 information blocks')
script=script.replace('max_steps=26','max_steps=30').replace('(2,3,2,3,3)','(2,3,2,3,3,2)').replace('cycle*5+block','cycle*6+block')
script=script.replace('len(wave)==26','len(wave)==30').replace('wave_23233','wave_232332')
script=script.replace("['steps']==26","['steps']==30").replace('pattern=[2,3,2,3,3]','pattern=[2,3,2,3,3,2]')
(W/'run_information_wave_232332_20261025.py').write_text(script,encoding='utf-8')
print('Prepared 232332 with its own equal-information, equal-step shuffled control.')
