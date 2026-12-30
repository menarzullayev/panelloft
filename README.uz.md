# panelloft

[English](README.md)

Oddiy Python kodi bilan silliq kuzov panellari va to‘liq 3D yig‘malar yasash.

**[Jonli demo](https://menarzullayev.github.io/panelloft/)**

![Solenne V12, old ko‘rinishi](docs/images/front.jpg)

Rasmdagi mashina **Solenne V12**, original dizayn. Uning 184 ta detali
[`examples/solenne_v12`](examples/solenne_v12) papkasidagi taxminan 1900 qator Python kodidan hosil
bo‘ladi: modellash dasturi, tayyor mesh va teksturalar ishlatilmagan. To‘liq qurish ikki yadroli
protsessorda 10 soniyaga yaqin vaqt oladi.

![Demo, mashina kesib ko‘rsatilgan](docs/images/section.jpg)

## Ishga tushirish

```bash
git clone https://github.com/menarzullayev/panelloft && cd panelloft
uv sync
cd examples && uv run python -m solenne_v12 solenne_v12.glb
```

Fayl formati nomining oxiridan tanlanadi, sozlamalar esa butun mashina shaklini o‘zgartiradi:

```bash
uv run python -m solenne_v12 low.glb low.3mf --roof -30 --wheelbase 80 --tail 40
uv run --extra cad python -m solenne_v12 solenne_v12.step
uv run python -m solenne_v12 --kit --scale 0.0416667 kit.3mf
```

Tayyor fayllar [relizlar sahifasida](https://github.com/menarzullayev/panelloft/releases/latest).

## Demo

| Vosita | Nima qiladi |
|---|---|
| Bo‘yoq va ko‘rinish | Olti bo‘yoq yoki istalgan rang, to‘rt qoplama, yetti ko‘rinish, eshik, qanot, chiroqlar |
| Shakl | Olti surgich butun mashinani birga egadi va uni yasaydigan buyruqni ko‘rsatadi |
| Bo‘yoqlarni solishtirish | Oltala mashina yonma-yon, birga aylanadi |
| Detallar | 184 ta detalni qidirish, yashirish, o‘lchamini ko‘rish yoki mashinani qismlarga ajratish |
| Kesim | Mashinani uch tekislikda kesib ko‘rsatadi |
| O‘lchash | Ikki nuqta orasidagi masofa va umumiy o‘lcham |
| Haydash | Pedallar, uzatmalar, aylanadigan g‘ildiraklar va brauzerda hosil bo‘ladigan V12 ovozi |
| Havo oqimi | Mashina atrofidagi havo chiziqlari, yerga bosish kuchi va qarshilikning taxminiy hisobi |
| Tahrirlash | Istalgan detalni surish, burish, o‘lchamini yoki rangini o‘zgartirish, bekor qilish |
| Maketini yasash | 1:24 maketni chop etib yig‘ish uchun yetti qadam va xarid ro‘yxati |
| Yuklab olish | STEP, GLB, STL, 3MF yoki siz o‘zgartirgan mashinaning o‘zi |

O‘zingizda ishga tushirish: `cd web && npm install && npm run model && npm run dev`.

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
| Shakl sozlamalari | [`shape.py`](examples/solenne_v12/shape.py) | Bitta silliq formula mashina atrofidagi fazoni egadi. Sahifada uning nusxasi ishlaydi |
| Natija | [`scene.py`](src/panelloft/scene.py) | Material va harakatlari bilan glTF, STL, nom va rangli 3MF |
| Aniq CAD | [`cad.py`](src/panelloft/cad.py) | Har bir detal retseptini [build123d](https://github.com/gumyr/build123d) bilan takrorlaydi: to‘rlar B-spline sirtga, yoylar haqiqiy yoyga aylanadi |
| Havo oqimi | [`flow.py`](tools/flow.py) | Ideal suyuqlik oqimini 800 000 katakli to‘rda hisoblaydi |

Qo‘shni panellar bitta sirtdan o‘qiydi, shuning uchun yorug‘lik aksi tirqishlardan uzilmay o‘tadi.

CAD uchun mashinaning ikkinchi nusxasi yozilmagan. Har bir `Solid` o‘zi qanday yasalganini eslab
qoladi, shuning uchun `panelloft.cad.exact(solid)` o‘sha shaklni aniq sirtlar bilan qayta quradi.

## Testlar

`uv run pytest` oddiy shakllarning aniq hajmini tekshiradi. Mashinada esa: har bir detal yopiqmi,
chap va o‘ng tomon tengmi, shinalar yerga tegib turibdimi, qo‘shni detallar bir-biriga tegmaydimi,
shu jumladan barcha surgichlar oxirigacha surilganda ham. O‘n bitta detalda ikki yadro natijasi
solishtiriladi, chop etish to‘plami 220 mm stolga sig‘ishi tekshiriladi. `web` papkasidagi `npm test`
sahifa va Python mashinani bir xil egishini tekshiradi.

## Cheklovlar

- Solenne V12 vizual model. U transport vositasi sifatida hisoblanmagan va sinalmagan.
- Havo chiziqlarida ishqalanish, girdob va turbulentlik yo‘q. Kuchlar tipik koeffitsiyentlardan olingan.
- STEP faqat asl shakldagi mashina uchun. O‘zgartirilgan mashina GLB, STL yoki 3MF qilib saqlanadi.
- 1:24 maketni hali hech kim chop etib ko‘rmagan.

## Reja

| Versiya | Nima qo‘shiladi |
|---|---|
| 0.1 | Mesh yadro, mashina, konfigurator |
| **0.2** | CAD yadro va STEP, shakl sozlamalari, chop etish to‘plami, demoda o‘n bitta vosita |
| 0.3 | Bosqichma-bosqich darsliklar va ikkinchi misol |
| 1.0 | Barqaror API, PyPI’da chiqarish |

## Mualliflik va litsenziyalar

Loyiha muallifi va rahbari [menarzullayev](https://github.com/menarzullayev). Kod Anthropic’ning
Claude AI modeli yordamida yozilgan.

Kod MIT, mashina va rasmlar CC BY 4.0, Blender skripti GPL. Batafsil: [LICENSES.md](LICENSES.md).
