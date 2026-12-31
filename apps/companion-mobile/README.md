# C-Cube Companion Mobile (My Trip Docent)

Expo / React Native app (iOS · Android · web) — Gen-Z personal FIT companion:
Landing → Plan (interview → Traveller DNA → journey) → Prep → Local docent → Translate → SOS.

## Run

```bash
cd apps/companion-mobile
npm ci
npx expo start        # scan the QR code with Expo Go
npx expo start --web  # browser
```

## Persona test (invited testers)

Web preview (installable on the phone's home screen): https://joakimjang.github.io/c-cube-travelos/

On Android open it in Chrome → menu → *Add to Home screen*. On iPhone open in Safari → Share → *Add to Home Screen*.

## Demo limits — tell testers

- Turkey-only **sample** catalog; prices are illustrative.
- Payment is **simulated**; nothing is booked. Wording is "booking request", never "confirmed".
- Reminders are in-app only. Location, speech and some features are limited on web.
- No supplier API (TravelShop / MyRealTrip / ShareValue) is connected yet; this will go through TravelOS adapters.

Please send feedback via GitHub Issues (label `persona-feedback`).
