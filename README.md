# 🏀 Lane Catcher
Un arcade de reflejos para la terminal: la bola rebota en arcos por tres zonas y tienes que tener la barra en el sitio correcto en cada rebote. ¡Encadena combos y sobrevive a las 8 oleadas!

## ✨ Características
- 🎯 Tres zonas (izquierda → centro → derecha): coloca la barra en la zona correcta en CADA uno de los 3 rebotes de la bola.
- 🔥 Multiplicador de combo (×1 → ×5) al encadenar 8/16/24/32 rebotes seguidos.
- 🌊 8 oleadas con curva de dificultad creciente.
- 🛡️ Power-up de escudo: atrápalo para acumular una carga que salva automáticamente el siguiente fallo (máximo 2) sin perder vida ni combo.
- 🏆 High score persistente (se guarda en `~/.lane_catcher_hs`).
- 💥 Efectos: screen shake en los fallos, barra reactiva al combo y partículas.
- 🎵 Música y efectos de sonido (vía `pygame`, opcional: el juego funciona en silencio si no está instalado).

## 🚀 Cómo jugar / ejecutar
```bash
# Opcional: sonido
pip install pygame

python3 lane_catcher.py
```

## 🎮 Controles
- ← / → o A / D: mover la barra entre zonas
- Espacio / Enter: empezar / confirmar
- Q o ESC: salir

## 🛠️ Tecnología
- Python 3 + `curses` (interfaz de terminal)
- `pygame.mixer` para el audio (opcional)
- Assets de audio (WAV) generados a medida — incluidos en `assets/`

## 📦 Parte de mi colección de juegos
Uno más de mis juegos de terminal hechos por afición. 🎮
