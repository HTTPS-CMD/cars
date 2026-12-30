<p align="center">
  <img src="assets/cover.svg" alt="CARS — car service, parts and workshops platform" width="100%">
</p>

<p align="center">
  <img src="assets/logo.svg" alt="CARS logo" width="96">
</p>

<h1 align="center">CARS</h1>

<p align="center">
  <b>A bilingual car-care platform: workshops, spare parts, and service history in one place.</b><br>
  <a href="https://https-cmd.github.io/cars/">🌐 Live overview</a> ·
  <a href="docs/architecture.md">Architecture</a> ·
  <a href="docs/api.md">API</a> ·
  <a href="docs/operations.md">Operations</a> ·
  <a href="SECURITY.md">Security</a>
</p>

<p align="center">
  <a href="https://github.com/HTTPS-CMD/cars/actions/workflows/pages.yml"><img alt="Pages" src="https://github.com/HTTPS-CMD/cars/actions/workflows/pages.yml/badge.svg"></a>
  <img alt="Django" src="https://img.shields.io/badge/Django-5.2-092E20?logo=django&logoColor=white">
  <img alt="DRF" src="https://img.shields.io/badge/DRF-REST-A30000">
  <img alt="Next.js" src="https://img.shields.io/badge/Next.js-15-000000?logo=nextdotjs&logoColor=white">
  <img alt="React" src="https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=000">
  <img alt="TypeScript" src="https://img.shields.io/badge/TypeScript-strict-3178C6?logo=typescript&logoColor=white">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white">
  <img alt="Redis" src="https://img.shields.io/badge/Redis-cache-DC382D?logo=redis&logoColor=white">
  <img alt="Docker" src="https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white">
  <img alt="Tailwind" src="https://img.shields.io/badge/Tailwind-3-06B6D4?logo=tailwindcss&logoColor=white">
  <img alt="RTL" src="https://img.shields.io/badge/RTL-Persian%20%2F%20Farsi-orange">
  <img alt="Dark mode" src="https://img.shields.io/badge/theme-light%20%2F%20dark-111827">
  <a href="LICENSE"><img alt="License: AGPL-3.0" src="https://img.shields.io/badge/license-AGPL--3.0-blue"></a>
</p>

---

## ✨ What it does

CARS connects the three sides of car maintenance on one platform:

| Panel | For | Highlights |
|---|---|---|
| 🚗 **Customer** | Vehicle owners | Service reminders by mileage and date, appointments, warranties, digital service history |
| 🔧 **Workshop** | Mechanics & garages | Bookings, repair orders, technicians, customer history, reviews |
| 📦 **Supplier** | Parts sellers | Parts catalogue matched to vehicles, quotes, orders |
| 🛡️ **Admin** | Operators | Users & roles, payments, SMS/maps/VIN integrations, audit log, one-click demo data |

A public website with SEO-friendly pages (workshops, parts, services) sits in front of all four panels.

## 🔁 How a service request flows

```mermaid
flowchart LR
    A([🚗 Customer<br/>books a service]) --> B{🔧 Workshop<br/>accepts?}
    B -- Yes --> C[🧾 Repair order<br/>opened]
    B -- No --> A
    C --> D{📦 Parts<br/>needed?}
    D -- Yes --> E[📦 Supplier<br/>quotes & ships]
    D -- No --> F
    E --> F[💳 Repair done<br/>& payment]
    F --> G[(📚 Service history<br/>& warranty saved)]
    G -. reminders .-> A
```

## 🧱 Architecture at a glance

```mermaid
flowchart TB
    subgraph Client
      W[Browser / PWA<br/>Next.js 15 · React 19]
    end
    subgraph Edge
      N[Nginx<br/>TLS · rate limits · static]
    end
    subgraph App
      W2[Next.js server<br/>SSR · ISR · BFF]
      API[Django · DRF<br/>REST + WebSocket]
      Q[Celery<br/>workers & beat]
    end
    subgraph Data
      PG[(PostgreSQL)]
      R[(Redis<br/>cache · queues)]
    end
    W --> N --> W2
    N --> API
    W2 --> API
    API --> PG
    API --> R
    Q --> R
    Q --> PG
```

## 🚀 Quick start (local)

Requirements: Python 3.12+, Node 22+, PostgreSQL and Redis (or use Docker).

```bash
cp .env.example .env              # development: APP_ENV=development, DJANGO_DEBUG=true
cd backend && python -m venv .venv && .venv/bin/pip install -r requirements/dev.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_demo      # demo data (development only)
.venv/bin/python manage.py runserver
```

```bash
cd frontend && npm install && npm run dev   # http://localhost:3000
```

Demo accounts (development only, password `Demo@12345`): admin `09120000001`, customer `09121111111`, mechanic `09122222221`, supplier `09123333331`. Full setup notes are in [`docs/`](docs/).

## 🧪 Quality

- **Backend:** `pytest` suite covering auth, MFA, security headers, integrations and demo-data idempotency.
- **Frontend:** TypeScript strict mode, ESLint, Vitest.
- **CI:** GitHub Pages workflow builds the overview site and checks that it loads after each change.

## 📂 Repository layout

```
backend/    Django project: config, apps (domains), common (runtime config, providers)
frontend/   Next.js app: app router pages, feature modules, design system
deploy/     Nginx configs and server ops scripts (backup, deploy, smoke test)
docs/       Architecture, API, panels and operations guides
site/       Static overview published to GitHub Pages
assets/     Logo and cover artwork
```

## 🔐 Security

Secrets live only in `.env` (git-ignored). Passwords and integration keys are encrypted at rest, OTP and MFA are enforced for staff, and every admin action is audit-logged. Report vulnerabilities as described in [SECURITY.md](SECURITY.md).

## 📄 License

Licensed under the [GNU Affero General Public License v3.0](LICENSE). If you run a modified version of this software as a network service, you must make its source available to its users.

## 🤝 Contributing

Issues and pull requests are welcome. Please run the test suites before opening a PR.

<p align="center"><sub>Built with Django, Next.js and a lot of coffee ☕</sub></p>
