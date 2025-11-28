"""
Factory Boy factories for GWR models.

These factories create test instances of Building, Entrance, Dwelling, and Code.
"""

from datetime import date
from decimal import Decimal

import factory

from apps.buildings.models import Building, Code, Dwelling, Entrance


class BuildingFactory(factory.django.DjangoModelFactory):
    """Factory for creating Building instances."""

    class Meta:
        model = Building

    egid = factory.Sequence(lambda n: 10000000 + n)
    canton = factory.Faker(
        "random_element", elements=["ZH", "BE", "VD", "GE", "BS", "AG", "SG", "LU"]
    )
    municipality_id = factory.Faker("random_int", min=1, max=9999)
    municipality_name = factory.Faker("city")

    # Coordinates - LV95
    coord_east_lv95 = factory.LazyFunction(
        lambda: Decimal(
            str(
                factory.Faker._get_faker().pyfloat(min_value=2485000, max_value=2833000)
            )
        )
    )
    coord_north_lv95 = factory.LazyFunction(
        lambda: Decimal(
            str(
                factory.Faker._get_faker().pyfloat(min_value=1075000, max_value=1295000)
            )
        )
    )

    # Coordinates - WGS84 (will be computed from LV95 in real usage)
    longitude = factory.LazyFunction(
        lambda: factory.Faker._get_faker().pyfloat(min_value=5.9, max_value=10.5)
    )
    latitude = factory.LazyFunction(
        lambda: factory.Faker._get_faker().pyfloat(min_value=45.8, max_value=47.9)
    )

    # Status and category
    status_code = 1004  # Existing
    category_code = 1020  # Residential

    # Optional fields
    construction_year = factory.Faker("random_int", min=1800, max=2024)
    area_m2 = factory.Faker("random_int", min=50, max=500)
    floors = factory.Faker("random_int", min=1, max=10)
    dwelling_count = factory.Faker("random_int", min=1, max=20)

    # Energy
    heating_system_1_code = 7410  # Heat pump
    energy_source_1_code = 7511  # Ambient heat

    export_date = factory.LazyFunction(date.today)


class EntranceFactory(factory.django.DjangoModelFactory):
    """Factory for creating Entrance instances."""

    class Meta:
        model = Entrance

    building = factory.SubFactory(BuildingFactory)
    edid = factory.Sequence(lambda n: n)
    egaid = factory.Sequence(lambda n: 100000000 + n)

    house_number = factory.Faker("building_number")
    street_name = factory.Faker("street_name")
    street_name_short = factory.LazyAttribute(
        lambda o: o.street_name[:20] if o.street_name else None
    )
    postal_code = factory.Faker("postcode")
    postal_locality = factory.Faker("city")

    is_official_address = True
    export_date = factory.LazyFunction(date.today)


class DwellingFactory(factory.django.DjangoModelFactory):
    """Factory for creating Dwelling instances."""

    class Meta:
        model = Dwelling

    building = factory.SubFactory(BuildingFactory)
    ewid = factory.Sequence(lambda n: n + 1)
    edid = 0

    dwelling_number = factory.Sequence(lambda n: str(n + 1))
    floor_code = factory.Faker(
        "random_element", elements=[3100, 3101, 3102, 3103, 3104]
    )
    status_code = 3004  # Existing
    area_m2 = factory.Faker("random_int", min=20, max=200)
    room_count = factory.Faker("random_int", min=1, max=8)
    kitchen_type_code = 1

    export_date = factory.LazyFunction(date.today)


class CodeFactory(factory.django.DjangoModelFactory):
    """Factory for creating Code instances."""

    class Meta:
        model = Code

    code_type = factory.Faker(
        "random_element", elements=["GSTAT", "GKAT", "GWAERZH1", "GENH1", "WSTWK"]
    )
    code_value = factory.Sequence(lambda n: 1000 + n)
    description_de = factory.Faker("sentence", nb_words=3, locale="de_DE")
    description_short_de = factory.LazyAttribute(
        lambda o: o.description_de[:20] if o.description_de else None
    )
    description_fr = factory.Faker("sentence", nb_words=3, locale="fr_FR")
    description_it = factory.Faker("sentence", nb_words=3, locale="it_IT")
