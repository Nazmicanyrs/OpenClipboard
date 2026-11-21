# OpenClipboard

"Your Clipboard. Your History. Your Control."

OpenClipboard, gizlilik odaklı, çevrimdışı çalışan ve SQLite FTS5 destekli modern masaüstü pano yönetim uygulamasıdır.

## Temel Özellikler

- **Pano Geçmişi & Akıllı Algılama**: Metin, zengin metin, URL, kod parçacıkları, komutlar, telefon numaraları ve görseller.
- **SQLite FTS5 Tam Metin Arama**: Anlık arama, kategori ve içerik türü filtreleme.
- **Hassas Veri Koruması**: API anahtarları, özel anahtarlar, JWT tokenlar ve Luhn algoritmalı kredi kartı tespiti ile yerel engelleme.
- **Güvenli Kasa (Secure Vault)**: Argon2id anahtar türetimi ve AES-256-GCM ile şifreli yedekleme ve dışa aktarma.
- **Görsel Yönetimi**: Görseller dosya sisteminde yönetilir; hızlı önizleme için küçük resim (thumbnail) önbelleği oluşturulur.
- **Modern Arayüz**: PySide6 tabanlı karanlık ve aydınlık tema destekli Fluent/Raycast tarzı tasarım.
- **Hızlı Yapıştırma**: Global klavye kısayolu (Ctrl+Shift+V / Cmd+Shift+V) ile açılan kayar pencere.

## Kurulum ve Çalıştırma

Gereksinimler: Python 3.12+

```bash
# Bağımlılıkları yükleyin
pip install PySide6 pydantic Pillow cryptography pytest

# Uygulamayı başlatın
python -m src.openclipboard.main
```

## Testleri Çalıştırma

```bash
python -m pytest tests/
```

## Geliştirici ve Lisans

- **Geliştirici**: [Nazmicanyrs](https://github.com/Nazmicanyrs)
- **Depo**: [https://github.com/Nazmicanyrs/OpenClipboard](https://github.com/Nazmicanyrs/OpenClipboard)
- **Lisans**: [OpenClipboard Non-Commercial License v1.0](LICENSE) — Kişisel kullanım ve değiştirme serbesttir; satılamaz, izinsiz yayınlanamaz ve reklam yoluyla gelir elde edilemez.
