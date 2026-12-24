# Ruang — AI Architectural Space & Floorplan Generator

Frontend aplikasi eksplorasi tata ruang rumah: Vue 3 + Vite + Tailwind CSS v4, menampilkan denah 2D interaktif (SVG) dan model 3D prosedural (Three.js). Tiga preset demo berjalan sepenuhnya offline. Backend/AI dikerjakan terpisah oleh rekan tim.

## Struktur kode

```text
src/
  components/   # Sidebar, ringkasan, panel 2D/3D, inspector, toast
  composables/  # State dan aksi workspace (useStudio)
  services/     # Request API, ekspor JSON, dan prosedur geometri 3D
  data/         # Preset demo lokal
  styles/       # Token Tailwind, tema, tipografi, komponen, dan layout viewport
```

`App.vue` hanya menghubungkan state dengan komponen. Alur state berada di `useStudio.js`, request AI di `layoutApi.js`, dan geometri dinding, bukaan pintu/jendela, serta label ukuran 3D ditangani di `threeModelBuilder.js`.

## Menjalankan frontend

Persyaratan: Node.js 20+ dan pnpm.

```bash
pnpm install
pnpm dev
```

Frontend berjalan di `http://localhost:5173`.

## Menghubungkan backend

Tanpa backend, preset lokal tetap bisa dipakai dan chat akan menampilkan pesan bahwa backend belum terhubung. Frontend memanggil endpoint relatif:

- `GET /api/gemini/models` → `{ defaultModel, options: [{ id, label, description? }] }`
- `POST /api/generate-layout` dengan body `{ lebar, panjang, kamarTidur, kamarMandi, preferensi, layoutSaatIni?, model? }` → layout JSON (`kavling`, `analisis_ruang`, `ruangan[]`), header opsional `X-Gemini-Model` berisi model yang dipakai.

Saat pengembangan, salin `.env.example` menjadi `.env.local`:

```env
VITE_API_PROXY_TARGET=http://localhost:3001
```

Vite akan mem-proxy `/api` ke backend rekanmu. Alternatif lain, isi `VITE_API_BASE_URL` untuk memanggil backend di origin lain (backend perlu mengizinkan CORS). Restart `pnpm dev` setelah mengubah env.

## Format kode

```bash
pnpm format       # rapikan source Vue, JavaScript, dan CSS
pnpm format:check # cek format tanpa mengubah file
```

## Build

```bash
pnpm build
pnpm preview
```

Catatan: output merupakan konsep pembagian ruang dan bukan gambar kerja konstruksi atau perhitungan struktur.
