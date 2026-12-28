# The hardware report

Homebrew can send one small report about the head unit and the car it is in. It is there to know which units and cars
Homebrew and its apps have to work on. **Nothing is sent unless you say yes**, and it can be switched off again under
Settings, "Share hardware info".

* It is sent once for each version of Homebrew, after you have opened it, and never while it works in the background.
* "What is shared" in the settings shows the whole report, word for word.
* There is no number for the car or the unit in it, so two reports cannot be told to come from the same car.

## What is in it

| | |
|---|---|
| Homebrew | version, release or beta |
| The unit | IHU version and whether it was detected or chosen, revision and structure of the board, version of Windows CE |
| Hardware | processor, cores, processor features, graphics (SGX or RGX), memory and storage: size and free |
| The car | the unit's own code numbers for model, engine, propulsion, gearbox, IHU level, amplifier, steering side, driver display, head-up display and connectivity; the model year |

What cannot be read is sent as `"unknown"`.

**The model year is worked out in the car from the VIN.** It is one of its 17 characters. The program reads the VIN from
the unit for that, takes that character and wipes its copy at once. The VIN is not sent, saved or written to a log.

## What is never in it

The VIN, serial numbers, a number for the installation, names of phones or networks, position, country, mileage, speed,
installed apps, repositories, settings, what you do, logs.

A server always sees the internet address that something is sent from. This one uses it for a moment, to slow down whoever
sends too much, and does not store it. It stores the day, not the time. Reports are deleted after 12 months.

## How it is built

* `core/platform/hardware.c` reads, and only reads. The car's settings come from the unit's `AppSettingLib.dll`. They are
  read in a thread of their own, with a time limit. If that ever ends the program, this version does not try it again.
* `core/store/telemetry.c` writes the report, asks for nothing without a yes and sends it. What the server answers is not
  used, apart from its status.
* `server/` is the server: a Cloudflare Worker that can take a report and nothing else. It has no way to read any. It keeps
  only the fields it knows, with values that make sense. `node server/test.mjs` tests it.
* `server/front/` is what has the public address, a Cloudflare Pages project: it hands a report on to the Worker, which has no
  address of its own. So the address holds a name that was chosen for it, and nothing about the account behind it.
* The address of the server is in every copy of the program, so it is no secret and nothing depends on it being one. It is
  not in the source, so that other people's builds send nothing: `build.py` takes it from the environment variable
  `TELEMETRY_URL`, which the automatic build has from the repository's secrets. Without it there is no telemetry and no
  question. With `preview` the question and the report are shown and nothing is sent; betas are built like that as long as
  there is no address.
* Anybody can send made-up reports to such a server, so the numbers are a hint and no proof. It takes 2000 a day at most.

### Putting the server online

With wrangler, logged in to the account. The real settings stay in `server/local/`, which git ignores.

1. `wrangler d1 create telemetry`. Copy `server/wrangler.toml` to `server/local/wrangler.toml`, put the database's ID in and
   make it `main = "../src/worker.js"`.
2. In `server/`: `wrangler d1 execute telemetry --remote -c local/wrangler.toml --file schema.sql`, then
   `wrangler deploy -c local/wrangler.toml`.
3. Copy `server/front.toml.example` to `server/local/front/wrangler.toml` and put a name in. In that folder:
   `wrangler pages project create <name> --production-branch main`, then `wrangler pages deploy --branch main`. A new address
   answers with 522 for the first minutes.
4. The repository's secret `TELEMETRY_URL` is `https://<name>.pages.dev/v1/report`.

`CLOSED = "1"` in the settings and step 2 again tells every car to stop sending with the version it has.
