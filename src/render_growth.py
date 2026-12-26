"""Capture the four local Plotly exhibits with the optional browser-test environment."""
from pathlib import Path

from playwright.sync_api import sync_playwright


def render():
    folder = Path(__file__).resolve().parents[1] / 'reports' / 'figures' / 'growth'
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page(viewport={'width': 1120, 'height': 555}, device_scale_factor=2)
            page.route('http**/*', lambda route: route.abort())
            for name in ('daytime', 'demand', 'backtest', 'density'):
                page.goto((folder / f'{name}.html').as_uri())
                page.wait_for_function("document.querySelector('.js-plotly-plot')?._fullLayout !== undefined")
                page.evaluate("document.fonts.ready")
                page.locator('.js-plotly-plot').screenshot(
                    path=folder / f'{name}.png', animations='disabled')
                print(f'Captured {name}.png')
        finally:
            browser.close()


if __name__ == '__main__':
    render()
