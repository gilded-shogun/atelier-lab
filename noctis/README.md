# NOCTIS / Light studio

![Свет и стекло](docs/hero.png)

Откройте **NOCTIS.html** локально. Поверните камеру, зафиксируйте кадр A, смените материал и включите сравнение. Дождитесь окончания рендера и сохраните PNG. Интернет и сервер не нужны.

![Сравнение сцен](docs/compare.jpg)

## Один движок, два способа запуска

Математика лучей, отражение, преломление и глубина резкости находятся в `src/lib.rs`. Нативный режим распределяет работу между потоками CPU. В браузере Web Workers запускают тот же код через WebAssembly и постепенно уточняют кадр.

```sh
cargo test --locked
cargo run --release -- render.png 1920 64 0 0 0
```

Аргументы по порядку — имя файла, ширина в пикселях, число проб на пиксель, сцена и материал от 0 до 3, угол поворота. Формат кадра 16∶9. Для быстрой пробы выберите ширину 640 и 4 пробы.

### Пересборка автономной версии

```powershell
rustup target add wasm32-unknown-unknown
cargo build --release --lib --target wasm32-unknown-unknown
Copy-Item target/wasm32-unknown-unknown/release/noctis_core.wasm web/noctis.wasm
python bundle.py
```

Сцены процедурные. Импорта внешних 3D-моделей нет.
