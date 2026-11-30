# gdocs-to-github-cloud-bot

Otomasi **cloud 24/7** berbasis **GitHub Actions** yang berjalan setiap hari pukul **21:00 WIB (`14:00 UTC`)** — tetap aktif meskipun laptop Anda mati.

## Cara Kerja

1. Mengambil pembaruan terbaru dari Google Docs [**Laporan Tren & Ide Repositori Harian**](https://docs.google.com/document/d/1Mg7pZ6mxJUeQF5dxGQZv52dW2Adpb_ovn9rGIC15ppQ/edit) (via export Markdown).
2. Mengekstrak seluruh ide repositori baru dari bagian `# Pembaruan: ...` terbaru.
3. Memeriksa `published_ideas.json` dan daftar repositori GitHub Anda agar tidak pernah membuat duplikat.
4. Memanggil **Gemini API** (`google-genai`, model `gemini-4-hydrogen`) untuk menghasilkan struktur & kode MVP lengkap beserta `README.md`, unit tests, `.gitignore`, dan `LICENSE` (MIT).
5. Membuat repositori **Public** baru di GitHub (`nazaa-arch`) dan langsung `git push` ke branch `main`.
6. Menyimpan riwayat ide yang sudah dipublikasikan kembali ke `published_ideas.json`.

## Setup Sekali Saja (2 Secrets di GitHub)

Agar workflow GitHub Actions bisa berjalan penuh di cloud, tambahkan **2 Repository Secrets** di menu **Settings → Secrets and variables → Actions → New repository secret**:

1. **`GEMINI_API_KEY`**
   - Dapatkan dari [Google AI Studio](https://aistudio.google.com/apikey).
2. **`GH_PAT`** (GitHub Personal Access Token)
   - Buat di [GitHub Developer Settings → Tokens (classic)](https://github.com/settings/tokens/new) dengan centang scope **`repo`** (atau Fine-grained PAT dengan izin *Administration: Read & Write* dan *Contents: Read & Write* untuk membuat repo baru).

*(Opsional)* Anda juga dapat menambahkan repository variable `GOOGLE_DOC_ID` atau `GEMINI_MODEL` (default: `gemini-4-hydrogen`).

## Menjalankan Secara Manual

Setelah kedua secret ditambahkan, Anda bisa langsung mengujinya kapan saja lewat tab **Actions → Daily Google Docs to GitHub Repos → Run workflow** (mendukung opsi `dry_run` untuk tes tanpa membuat repo).

## Tes Lokal

```bash
python -m unittest discover -s tests -v
```

## Lisensi

MIT License — lihat [LICENSE](LICENSE).
