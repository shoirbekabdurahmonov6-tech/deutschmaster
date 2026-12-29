#!/bin/bash
# dist/ dagi tayyor versiyani ochiq “Releases” sahifasiga chiqaradi. Faqat GitHub Actions ichida: nashr.yml va ruxsat.yml chaqiradi.
# Kerak: GH_TOKEN (contents: write), GITHUB_REPOSITORY; $1 = yorliq qo‘yiladigan commit; dist/ da EXE, APK, yangilanish.json, izoh.md
set -euo pipefail
version=$(python -c "from core import config; print(config.APP_VERSION)")
home=$(python -c "from core import config; print(config.UPDATE_PAGE.split('github.com/')[1].removesuffix('/releases'))")
repo=$GITHUB_REPOSITORY
if [ "$home" != "$repo" ]; then
  echo "::error::Ilovalar yangi versiyani $home dan kutadi, bu repo esa $repo. Asl repoda chiqaring."
  exit 1
fi
if gh release view "v$version" --repo "$repo" > /dev/null 2>&1; then
  echo "::error::$version allaqachon chiqarilgan yoki tugallanmagan qoralamasi qolgan (uni Releases sahifasida o‘chiring). Yangi versiya bo‘lsa, core/config.py da versiya raqamini oshiring."
  exit 1
fi
# Avval qoralama: hamma fayl yuklanib bo‘lgunicha foydalanuvchilarda xabar chiqmaydi.
gh release create "v$version" --repo "$repo" --draft --target "$1" --title "DeutschMaster AI $version" --notes-file dist/izoh.md \
  dist/DeutschMaster_AI_* dist/yangilanish.json
gh release edit "v$version" --repo "$repo" --draft=false --latest
