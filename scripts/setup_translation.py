import re
from argostranslate import package, translate


def main():
    package.update_package_index()
    available = package.get_available_packages()
    errors = []
    for src, dst, sample, expected in [
        ("en", "ko", "Michael Burry buys Broadcom shares.", r"[가-힣]"),
        ("ko", "en", "미국 주식 거래가 증가했습니다.", r"[A-Za-z]"),
    ]:
        try:
            if not any(p.from_code == src and p.to_code == dst for p in package.get_installed_packages()):
                model = next(p for p in available if p.from_code == src and p.to_code == dst)
                package.install_from_path(model.download())
            if src == "ko":
                from fetch_signals import translate_retail_title
                output = translate_retail_title(sample)
            else:
                output = translate.translate(sample, src, dst)
            if not output or not re.search(expected, output):
                raise RuntimeError("Unexpected translation output")
            print(f"{src} -> {dst} smoke test: {output}")
        except Exception as exc:
            errors.append(f"{src} -> {dst}: {exc!r}")
    if errors:
        raise RuntimeError("; ".join(errors))


if __name__ == "__main__":
    main()
