<div align="center">

<img src="docs/screenshots/lane-catcher.png" alt="Lane Catcher en la terminal" width="720">

# 🏀 Lane Catcher

**Un arcade de reflejos para la terminal: la bola rebota por tres zonas y tienes que tener la barra en el sitio correcto en cada rebote.**

![Python](https://img.shields.io/badge/Python-3-3776AB?style=flat-square&logo=python&logoColor=white)
![Terminal](https://img.shields.io/badge/Terminal-curses-2E2E2E?style=flat-square&logo=gnometerminal&logoColor=white)
![Dependencias](https://img.shields.io/badge/deps-pygame%20(opcional)-orange?style=flat-square)
![Licencia](https://img.shields.io/badge/Licencia-MIT-green?style=flat-square)

</div>

---

## Qué es esto

La bola cae desde una ventana arriba a la izquierda y rebota en arcos sucesivos por las tres zonas: **izquierda → centro → derecha → salida**. Tienes que tener la barra colocada en la zona correcta en CADA uno de los 3 rebotes. Si fallas uno, la bola se cae al suelo y pierdes vida. Encadena combos y sobrevive a las **8 oleadas**.

- 🎯 Tres zonas (z1 / z2 / z3): coloca la barra en la correcta en cada rebote.
- 🔥 Multiplicador de combo (×1 → ×5) al encadenar 8 / 16 / 24 / 32 rebotes seguidos.
- 🌊 8 oleadas con curva de dificultad creciente.
- 🛡️ Power-up de escudo: atrápalo para acumular una carga (máx. 2) que salva automáticamente el siguiente fallo sin perder vida ni combo.
- 🏆 High score persistente en `~/.lane_catcher_hs`.
- 💥 Efectos: screen shake en los fallos, barra reactiva al combo y partículas.

## 🎮 Cómo se juega

| Tecla | Acción |
| --- | --- |
| `←` / `→` · `A` / `D` | Mover la barra entre zonas |
| `Espacio` / `Enter` | Empezar / confirmar |
| `Q` / `ESC` | Salir |

## 🚀 Cómo ejecutar

```bash
python3 lane_catcher.py
```

El sonido es opcional (el juego corre en silencio sin él):

```bash
pip install pygame
```

## 🛠️ Bajo el capó

- **Python 3** con la librería estándar `curses` para la interfaz de terminal.
- `pygame.mixer` para música y efectos (opcional, degrada en silencio si falta).
- Assets de audio (WAV) generados a medida, incluidos en `assets/`.
- Lógica de física de rebotes por arcos, sistema de combos, oleadas y power-ups en un único módulo autocontenido.

## 📦 Créditos

Hecho por [@gavilanbe](https://github.com/gavilanbe). Uno más de mi colección de juegos de terminal. 🎮

## 📄 Licencia

[MIT](LICENSE)
