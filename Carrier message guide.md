# Carrier message guide

How to report delays so that customers and depots get correct information quickly.
The system understands free text, but messages in this format are processed faster and with fewer errors.

## Format

```
PLATE – delay X min – reason – delivered stops
```

| Part | Example | Why |
|---|---|---|
| Plate | `2AC 1111` | WhatsApp from your own phone: optional (the system knows your route from your number) – if written, it is used as a check. E-mail: required |
| Delay | `30 min`, `1.5 h`, `30-45 min` | a range is counted as the upper value |
| Reason | `traffic D1`, `breakdown`, `border`, `accident` | an accident is always passed to the dispatcher |
| Delivered stops | `delivered up to 5`, `delivered 1, 2`, `up to 5 except 3` | these customers will not get a delay SMS |

Examples:
```
2AC 1111 – 30 min – traffic D1 – delivered up to 5
3BC 4567 – 20 min – traffic – delivered up to 6 except 4
BA-123AB – 60 min – border
1AB 2345 – breakdown, delay unknown
```

## Rules

- **One message = one vehicle.** Several vehicles → several messages.
- **Write from your own phone.** The system finds your route by your number; the plate is then optional. If you write it, it must match today's vehicle – otherwise you get a question.
- **E-mail from the carrier's dispatch: always write the plate.**
- **Unknown delay:** write it (`delay unknown`) – the dispatcher will contact you.
- **No delay:** a short "on schedule" is enough; no customer is notified.
- **Questions from the system** ("Are these stops delivered? YES / NO") – answer as soon as possible. If you do not answer, those customers get no update.
- **Casual chat** in the same group is fine, but avoid writing a plate together with minutes unless it is a delay report.

## What happens next

| Situation | What the system does |
|---|---|
| Plate and delay known | new ETA → SMS to customers, e-mail to depots |
| Stop planned earlier but not scanned | holds that notification and asks the driver |
| No route by phone and missing plate / plate not on any route | asks the driver + alerts the dispatcher |
| Plate does not match the sender's route | nothing is sent, asks the driver to confirm + alerts the dispatcher |
| Unknown delay, breakdown, accident | alerts the dispatcher with the contacts to inform |
| Message from an unknown group / address | alerts the dispatcher, no automatic action |
| AI unavailable | alerts the dispatcher with the route and contacts found without AI; nothing is sent automatically |

## For the dispatcher

An alert contains: channel (WhatsApp group / e-mail), message ID, reason, original text and either the contacts of the affected route or the carrier's routes for the day.
After solving it with the driver (e.g. correct plate, delay estimate, reload to another vehicle or reschedule), inform the listed contacts.

---

# Návod pre dopravcov (SK)

**Formát:** `ŠPZ – meškanie X min – dôvod – doručené zastávky`
Príklad: `2AC 1111 – 30 min – zápcha D1 – doručené po 5`

- Doručené zastávky stačí napísať rozsahom: „doručené po 5“. Ak si niektorú vynechal: „po 6 okrem 4“.

- Jedna správa = jedno vozidlo. Píš zo svojho telefónu – systém pozná tvoju trasu podľa čísla, ŠPZ potom nie je povinná. Ak ju napíšeš, musí sedieť s dnešným autom.
- Meškanie nevieš odhadnúť? Napíš „meškanie neznáme“ – ozve sa dispečer.
- Na otázku systému (ÁNO / NIE) odpovedz čo najskôr, inak zákazník nedostane informáciu.
- Bežný chat v skupine nevadí, len nepíš ŠPZ s minútami, ak nejde o hlásenie meškania.
