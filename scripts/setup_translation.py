from argostranslate import package, translate

def main():
    package.update_package_index()
    models = [p for p in package.get_available_packages() if p.from_code == "en" and p.to_code == "ko"]
    if not models:
        raise RuntimeError("No direct English to Korean Argos model available")
    if not any(p.from_code == "en" and p.to_code == "ko" for p in package.get_installed_packages()):
        package.install_from_path(models[0].download())
    sample = translate.translate("Michael Burry buys Broadcom shares.", "en", "ko")
    if not any("\uac00" <= c <= "\ud7a3" for c in sample):
        raise RuntimeError("Korean translation smoke test failed")
    print("Korean smoke test:", sample)

if __name__ == "__main__":
    main()
