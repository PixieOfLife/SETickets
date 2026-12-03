# SETickets
### Scan. Enter. Ticketing.

A ticketing platform. Because apparently building a normal application wasn't enough.

SETickets is an academic development project built using Python, FastAPI, React, MongoDB and Docker. It handles event management, ticket issuance, payments, QR-based entry and offline check-in.

It was originally supposed to be a relatively straightforward ticketing application.

That didn't happen.

---

## The origin story

The original plan was simple enough.

Python, MongoDB, a backend API and a frontend. Nothing particularly complicated.

I even left myself a note:

> "what we thinking, the classic mongodb and python here should be fine TM < remember this me in 60 hours"

I would like to formally apologise to past me.

The project started growing. Authentication needed doing. Then organisations. Then events. Then ticket types. Then payment processing. Then QR codes. Then offline check-in.

At some point, microservices entered the conversation.

Now, I am fully aware that monolithic architectures exist. I know they are an option. I know they would have made this project considerably easier to manage.

I simply decided that wasn't going to be my problem.

One service became several. A database API appeared. An image service appeared. A payment service appeared.

And when the original 60-hour plan was already fighting for its life, I added another three services.

Because apparently the correct response to a lack of time is to introduce more network boundaries, more Docker containers and more opportunities for something to return HTTP 500.

Was it necessary? No.

Did I want to do it? Yes.

Could I have made it even worse? Absolutely.

### A note on the naming conventions

The service names are intentional.

- `main-microhell`
- `db-micopain`
- `event-babana`
- `payment-heehee`
- `image-microwave`
- `ngin-nox`

I refuse to apologise for these.

They are the only thing keeping the architecture emotionally stable.

---

## What does it actually do?

Underneath the questionable architectural decisions, SETickets is an actual ticketing platform.

### Event management
- User registration and authentication.
- Attendee and organiser roles.
- Organisation management.
- Event creation and management.
- Event capacity management.
- Ticket types and pricing.
- Event statistics.

### Ticketing and payments
- Ticket purchasing and issuance.
- PayFast integration.
- Individual QR codes.
- Time-based rotating ticket codes (TOTP).
- Ticket cancellation.
- Check-in tracking.

### Offline check-in

Because apparently the ticketing platform also needed to survive the internet disappearing.

The offline check-in functionality includes:

- Event synchronisation packs.
- Local ticket data using IndexedDB.
- Offline QR validation.
- TOTP and code snapshot verification.
- Locally queued check-ins.
- Synchronisation once connectivity returns.

The idea is simple: event staff should still be able to scan tickets when the venue network decides that today is a good day to stop existing.

---

## Architecture

SETickets uses a microservice architecture.

Not because a microservice architecture was strictly necessary, but because I wanted to experiment with one.

Each service has its own responsibility and communicates with other services through HTTP APIs.

| Service | Responsibility |
|---|---|
| `main-microhell` | Main API, authentication and frontend |
| `event-babana` | Event management, tickets and check-in |
| `db-micopain` | Database operations and data access |
| `payment-heehee` | PayFast integration |
| `image-microwave` | Image and QR generation |
| `ngin-nox` | Reverse proxy |

MongoDB provides persistent storage, while Docker Compose handles orchestration and internal networking.

Could some of these services have been combined?

Yes.

Would that have made my life easier?

Almost certainly.

Did I do that?

No.

---

## Technology stack

**Backend**
- Python
- FastAPI
- PyMongo
- Pydantic
- PyJWT
- PyOTP
- HTTPX

**Frontend**
- React
- JavaScript
- Vite
- React Router
- IndexedDB
- OTPAuth
- React QR Scanner

**Infrastructure**
- Docker
- Docker Compose
- Nginx
- MongoDB

**Payments**
- PayFast

---

## Running the application

### Requirements

- Docker
- Docker Compose
- Git

Clone the repository:

```bash
git clone https://github.com/PixieOfLife/SETickets.git
cd SETickets
```

Create the environment file:

```bash
cp .env.example .env
```

Configure the required environment variables.

Start everything:

```bash
docker compose up --build -d
```

Check the containers:

```bash
docker compose ps
```

Access the application:

```text
http://localhost
```

View logs:

```bash
docker compose logs -f
```

Stop the application:

```bash
docker compose down
```

To remove persistent database volumes as well:

```bash
docker compose down -v
```

Warning: This deletes persisted application data. Please don't blame me if you run it without reading this.

---

## Development notes

A small amount of context about how this project was developed:

The original development notes are still included in the repository. They document decisions, ideas, scope changes and occasional moments of questionable judgement.

Some comments were originally written in a slightly less academic tone.

For example, the original documentation style occasionally resembled:

> "f me"

These comments were subsequently subjected to AI-assisted professionalisation.

Unfortunately, AI credits are a finite resource, and at some point I had to decide whether to spend them on improving the application or translating my increasingly questionable internal monologue into something suitable for a lecturer.

The comments won some battles. The architecture won the war.

---

## Lessons learned

Despite the questionable decisions, this project provided practical experience with:

- REST API development.
- Microservice architecture.
- Inter-service communication.
- Database abstraction.
- Authentication and authorisation.
- Payment gateway integration.
- QR and TOTP verification.
- Offline-first application design.
- Docker containerisation.
- Debugging distributed applications.

One particularly valuable lesson:

Just because you *can* split something into another microservice doesn't mean you should.

I learned this lesson.

I simply chose not to act on it.

---

## Project status

SETickets is an academic development project.

It demonstrates an exploration of full-stack development, distributed application architecture and practical software engineering.

It is not presented as a fully production-hardened commercial ticketing platform. Further work would be required around security, authorisation, automated testing, monitoring and operational reliability.



---

## Future development

> nha i did not learn my lesson next one gonna see how fast we get 100 microserves for a toaster app in php

---

**SETickets Scan. Enter. Try not to break production.**
