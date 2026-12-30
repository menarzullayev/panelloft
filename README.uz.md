# panelloft

[English](README.md)

Oddiy Python kodi bilan silliq kuzov panellari va to‘liq 3D yig‘malar yasash.

**[Jonli demo](https://menarzullayev.github.io/panelloft/)**

![Solenne V12, old ko‘rinishi](docs/images/front.jpg)

Rasmdagi mashina **Solenne V12**, original dizayn. Uning 179 ta detali
[`examples/solenne_v12`](examples/solenne_v12) papkasidagi taxminan 1600 qator Python kodidan hosil
bo‘ladi: modellash dasturi, tayyor mesh va teksturalar ishlatilmagan. To‘liq qurish ikki yadroli
protsessorda 10 soniyaga yaqin vaqt oladi.

## Ishga tushirish

```bash
git clone https://github.com/menarzullayev/panelloft && cd panelloft
uv sync
cd examples && uv run python -m solenne_v12 solenne_v12.glb
```

Hosil bo‘lgan `.glb` faylni Blender yoki istalgan glTF ko‘ruvchida oching, yoki konfiguratorni
ishga tushiring:

```bash
cd web && npm install && npm run model && npm run dev
```

Unda bo‘yoq ranglari, kamera ko‘rinishlari, ochiladigan eshiklar, ko‘tariladigan qanot va
chiroqlar bor. Interfeys inglizcha va o‘zbekcha.

## Panel yasash

```python
import numpy as np
from panelloft import Material, Scene, Solid, circle, extrude, panel, xy

# 1. Ko‘rinadigan sirtdagi nuqtalar to‘ri
x, y = np.meshgrid(np.linspace(-200, 200, 40), np.linspace(-120, 120, 24), indexing="ij")
z = 40 - (x / 40) ** 2 - (y / 30) ** 2

# 2. Qalinlik va yumaloq chet beramiz, keyin yopiq jismga aylantiramiz
skin = Solid.from_grids(panel(np.stack([x, y, z], -1), thick=4, radius=2, toward=(0, 0, 1)))

# 3. Teshamiz, bo‘yaymiz, saqlaymiz
scene = Scene("panel")
scene.add("skin", skin - extrude(circle(60), 200, xy(-50)), Material("red", "#7d0a14", coat=1))
scene.write_glb("panel.glb")
```

## Qanday ishlaydi

| Bosqich | Qayerda | Nima bo‘ladi |
|---|---|---|
| Dizayn jadvallari | [`form.py`](examples/solenne_v12/form.py) | Mashina bo‘ylab 13 ta kesimdagi sonlar spline bilan ulanadi |
| Asosiy sirtlar | `Form.lower`, `Form.canopy` | Istalgan joy uchun sirtdagi nuqtani beradigan funksiyalar |
| Panellar | [`surface.py`](src/panelloft/surface.py) | Sirtning bir bo‘lagi qalinlik va yumaloq chet oladi |
| Jismlar | [`solid.py`](src/panelloft/solid.py) | To‘rlar tikiladi va bir tomonga qaratiladi, natijada mesh yopiq bo‘ladi |
| Kesish va qo‘shish | [manifold3d](https://github.com/elalish/manifold) | G‘ildirak o‘yiqlari, tirqishlar, panjara, dvigatel qismlari |
| Natija | [`scene.py`](src/panelloft/scene.py) | Normallar, materiallar va harakatlar bitta glTF faylda |

Qo‘shni panellar bitta sirtdan o‘qiydi, shuning uchun yorug‘lik aksi tirqishlardan uzilmay o‘tadi.

## Testlar

`uv run pytest` oddiy shakllarning aniq hajmini tekshiradi. Mashinada esa: har bir detal yopiqmi,
chap va o‘ng tomon tengmi, shinalar yerga tegib turibdimi, to‘qqiz juft qo‘shni detal bir-biriga
tegmaydimi.

## Cheklovlar

- Natija uchburchakli mesh. build123d orqali STEP eksporti v0.2 ga rejalashtirilgan.
- Solenne V12 vizual model. U transport vositasi sifatida hisoblanmagan va sinalmagan.

## Reja

| Versiya | Nima qo‘shiladi |
|---|---|
| **0.1** | Mesh yadro, mashina, konfigurator |
| 0.2 | CAD yadro va STEP eksporti, brauzerda shaklni o‘zgartiradigan surgichlar |
| 0.3 | Bosqichma-bosqich darsliklar va ikkinchi misol |
| 1.0 | Barqaror API, PyPI’da chiqarish |

## Mualliflik va litsenziyalar

Loyiha muallifi va rahbari [menarzullayev](https://github.com/menarzullayev). Kod Anthropic’ning
Claude AI modeli yordamida yozilgan.

Kod MIT, mashina va rasmlar CC BY 4.0, Blender skripti GPL. Batafsil: [LICENSES.md](LICENSES.md).
