# Baymaxxing: System Architecture and Class Design

Group 07, Section M. Card S1-03. Related: NFR-03, NFR-07, NFR-11.

## Architecture

A PySide6 desktop application with SQLite storage, built in layers.

```mermaid
flowchart TD
    UI["Presentation: ui/"] --> APP["Application: services/ and forecasting/"]
    APP --> DOM["Domain: domain/"]
    APP --> REPO["DatabaseRepository: data/"]
    APP --> PROV["AQIProvider: providers/"]
    REPO --> DB[(SQLite)]
    PROV --> API["External AQI API"]
```

- UI classes call services only. They never run SQL or call the API directly.
- `domain/` imports nothing from the other layers.
- All SQL lives in `DatabaseRepository` and uses parameterised queries.
- All API code sits behind `AQIProvider`.
- Network calls run off the GUI thread.

## Class structure

```mermaid
classDiagram
    class ForecastStrategy {
        <<abstract>>
        is_available(location)
        predict(location)
    }
    class AQIProvider {
        <<abstract>>
        fetch_current(location)
        fetch_forecast(location)
        fetch_history(location, days)
    }
    ForecastStrategy <|-- MLForecastStrategy
    ForecastStrategy <|-- ExternalForecastStrategy
    ForecastStrategy <|-- StatisticalForecastStrategy
    ForecastService o-- ForecastStrategy
    ExternalForecastStrategy --> AQIProvider
    AQIService --> AQIProvider
    AQIService --> DatabaseRepository
    MLForecastStrategy --> DatabaseRepository
    StatisticalForecastStrategy --> DatabaseRepository
    AuthService --> DatabaseRepository
    ProfileService --> DatabaseRepository
    LocationService --> DatabaseRepository
    ExposureDiaryService --> DatabaseRepository
    HealthAdvisoryService --> Translator
```

Domain classes: `User`, `HealthProfile`, `Location`, `AQIRecord`, `Forecast`, `ForecastPoint`, `ExposureRecord`. `SafeTimePlanner` works on a `Forecast`. Method signatures are in the code.

## Key behaviour

- **Forecast selection:** ML (if validated and enough data), then provider forecast, then statistical baseline. If none works, show "forecast unavailable". The result carries its method name.
- **API failure:** return the last saved reading marked as stale, or an unavailable state.
- **Guests:** AQI, forecast, general advice, planner, history and language. Profile, diary, summaries, saved locations and account deletion require login, enforced in services.

## OOP principles

- Abstraction: `ForecastStrategy`, `AQIProvider`.
- Inheritance: the three strategies extend `ForecastStrategy`.
- Polymorphism: `ForecastService` calls `predict()` on any strategy.
- Encapsulation: SQL stays inside `DatabaseRepository`.
- Composition: services receive repository and provider objects.

## Card to module map

| Cards | Modules |
| --- | --- |
| S1-04 | `data/`, `domain/models.py` |
| S1-05 | `ui/main_window.py`, `main.py` |
| S2-01, S2-02 | `providers/`, `services/aqi_service.py` |
| S2-04, S2-09 | `services/location_service.py`, `ui/location_view.py` |
| S2-06, S2-07 | Auth and profile services and views |
| S2-08, S3-01 to S3-03 | `forecasting/`, `services/forecast_service.py` |
| S3-05 to S3-07 | Advisory and planner services and views |
| S3-08, S3-09 | `services/diary_service.py`, diary and summary views |
| S3-10 | `services/translator.py`, `i18n/` |

## Decisions

- GUI library is PySide6.
- Seven health profiles: General, Child, Elderly, Pregnant, Asthma or respiratory, Heart condition, Outdoor worker.
- The admin panel (OPT-01) is not part of the core design.
- The schema (S1-04) needs all pollutant columns, a saved locations table and diary duration in minutes.
- Passwords use salted `hashlib.scrypt`.
- Store time in UTC, display in Bangladesh time.
