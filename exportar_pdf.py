from pathlib import Path
import subprocess
import sys
import tempfile
import importlib
from playwright.sync_api import sync_playwright


def _instalar_chromium_playwright() -> None:
    cmd = [sys.executable, "-m", "playwright", "install", "chromium"]
    print("Chromium no esta instalado. Instalando automaticamente...")
    subprocess.run(cmd, check=True)


def _asegurar_pillow() -> None:
    try:
        importlib.import_module("PIL.Image")
    except Exception:
        print("Pillow no esta instalado. Instalando automaticamente...")
        subprocess.run([sys.executable, "-m", "pip", "install", "pillow"], check=True)


def exportar_pdf() -> Path:
    base_dir = Path(__file__).resolve().parent
    html_path = base_dir / "html.html"
    output_path = base_dir / "cv_loop_it.pdf"

    if not html_path.exists():
        raise FileNotFoundError(f"No se encontro el archivo: {html_path}")

    def _generar() -> None:
        _asegurar_pillow()
        Image = importlib.import_module("PIL.Image")

        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1600, "height": 900})
            page.goto(html_path.as_uri(), wait_until="networkidle")
            page.emulate_media(media="screen")
            page.wait_for_timeout(900)

            # Compacta secciones densas solo para el PDF sin tocar el HTML fuente.
            page.add_style_tag(
                content="""
                #experiencia,
                #proyectos {
                    padding-top: 22px !important;
                    padding-bottom: 22px !important;
                }

                #experiencia .section-head,
                #proyectos .section-head {
                    margin-bottom: 12px !important;
                }

                #experiencia .timeline {
                    gap: 8px !important;
                }

                #experiencia .timeline-item {
                    padding: 12px !important;
                }

                #experiencia .timeline-item p {
                    font-size: 0.9rem !important;
                    line-height: 1.45 !important;
                }

                #proyectos .grid-3 {
                    gap: 10px !important;
                }

                #proyectos .card {
                    padding: 14px !important;
                }

                #proyectos .project-media {
                    aspect-ratio: 16 / 9 !important;
                    margin-bottom: 10px !important;
                }

                #proyectos .card h3 {
                    font-size: 1rem !important;
                    margin-bottom: 8px !important;
                }

                #proyectos .card p {
                    font-size: 0.9rem !important;
                    line-height: 1.45 !important;
                }
                """
            )

            anchors_css = page.evaluate(
                """
                () => {
                    const ids = ["experiencia", "certificaciones"];
                    const values = [];
                    for (const id of ids) {
                        const el = document.getElementById(id);
                        if (el) {
                            values.push(el.getBoundingClientRect().top + window.scrollY);
                        }
                    }
                    return values;
                }
                """
            )

            scroll_height_css = page.evaluate(
                "Math.max(document.body.scrollHeight, document.documentElement.scrollHeight)"
            )

            with tempfile.TemporaryDirectory() as tmp_dir:
                screenshot_path = Path(tmp_dir) / "full_page.png"
                page.screenshot(path=str(screenshot_path), full_page=True)

                image = Image.open(screenshot_path).convert("RGB")
                width, height = image.size

                # Relacion de A4 horizontal: 297 / 210
                a4_landscape_ratio = 297 / 210
                slice_height = max(int(width / a4_landscape_ratio), 1)

                scale_y = height / max(float(scroll_height_css), 1.0)
                anchor_pixels = sorted(
                    {
                        int(anchor * scale_y)
                        for anchor in anchors_css
                        if 0 < int(anchor * scale_y) < height
                    }
                )

                page_starts = [0]
                for anchor in anchor_pixels:
                    if anchor - page_starts[-1] > 120:
                        page_starts.append(anchor)

                ranges = []
                for i, start in enumerate(page_starts):
                    end = page_starts[i + 1] if i + 1 < len(page_starts) else height
                    if end > start:
                        ranges.append((start, end))

                pages = []
                for start, end in ranges:
                    y = start
                    while y < end:
                        bottom = min(y + slice_height, end)
                        chunk = image.crop((0, y, width, bottom))

                        if chunk.height < slice_height:
                            padded = Image.new("RGB", (width, slice_height), (3, 8, 12))
                            padded.paste(chunk, (0, 0))

                            # Extiende el color/gradiente del borde inferior para evitar banda negra.
                            remaining = slice_height - chunk.height
                            if remaining > 0 and chunk.height > 0:
                                bottom_strip = chunk.crop((0, chunk.height - 1, width, chunk.height))
                                fill = bottom_strip.resize((width, remaining))
                                padded.paste(fill, (0, chunk.height))

                            chunk = padded

                        pages.append(chunk)
                        y += slice_height

                if not pages:
                    raise RuntimeError("No se pudo generar contenido para el PDF.")

                pages[0].save(
                    output_path,
                    format="PDF",
                    save_all=True,
                    append_images=pages[1:],
                    resolution=150.0,
                )

            browser.close()

    try:
        _generar()
    except Exception as e:
        msg = str(e)
        if "Executable doesn't exist" in msg or "playwright install" in msg:
            _instalar_chromium_playwright()
            _generar()
        else:
            raise

    return output_path


if __name__ == "__main__":
    try:
        ruta = exportar_pdf()
        print(f"PDF generado correctamente en: {ruta}")
    except Exception as e:
        print("No se pudo generar el PDF.")
        print("Detalle:", e)
        print("\nSi es la primera vez, instala dependencias con:")
        print("pip install playwright")
        print("python -m playwright install chromium")
