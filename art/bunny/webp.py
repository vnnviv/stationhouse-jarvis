import sys,glob
from PIL import Image
for n in sys.argv[1:]:
    fr=[Image.open(x).convert('RGBA') for x in sorted(glob.glob(f'f/{n}-*.png'))]
    fr[0].save(f'emotes/{n}.webp',save_all=True,append_images=fr[1:],duration=50,loop=0,quality=74,method=3,minimize_size=False,disposal=2 if False else 0)
    fr[{'hug':40,'hide':46,'melt':44,'cheer':11,'wave':16,'point':16,'think':30,'sleep':46}.get(n,10)].save(f'emotes/{n}-still.webp',quality=85)
