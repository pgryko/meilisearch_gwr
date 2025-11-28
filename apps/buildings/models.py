"""
Building, Entrance, Dwelling, and Code models for GWR data.

These models store data from the Swiss Federal Building and Dwelling Registry (GWR).
Coordinates are stored in both LV95 (Swiss national) and WGS84 (web standard) systems.
"""

from django.db import models


class Building(models.Model):
    """
    Swiss Federal Building Registry building.

    Each building has a unique EGID (Eidgenössischer Gebäudeidentifikator).
    Coordinates are stored in both LV95 and WGS84 systems.
    """

    # Primary identifier
    egid = models.BigIntegerField(
        primary_key=True,
        help_text="Federal Building ID (Eidgenössischer Gebäudeidentifikator)",
    )

    # Location - Administrative
    canton = models.CharField(
        max_length=2,
        help_text="Canton code (e.g., ZH, BE, VD)",
    )  # Indexed via composite (canton, municipality_id)
    municipality_id = models.IntegerField(
        db_index=True,
        help_text="BFS municipality number",
    )
    municipality_name = models.CharField(
        max_length=100,
        help_text="Municipality name",
    )
    egrid = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        help_text="Federal land registry ID",
    )

    # Coordinates - LV95 (Swiss national system, EPSG:2056)
    coord_east_lv95 = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        blank=True,
        null=True,
        help_text="LV95 East coordinate (Easting)",
    )
    coord_north_lv95 = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        blank=True,
        null=True,
        help_text="LV95 North coordinate (Northing)",
    )

    # Coordinates - WGS84 (for web maps, EPSG:4326)
    longitude = models.FloatField(
        blank=True,
        null=True,
        db_index=True,
        help_text="WGS84 longitude",
    )
    latitude = models.FloatField(
        blank=True,
        null=True,
        db_index=True,
        help_text="WGS84 latitude",
    )

    # Building status and classification
    status_code = models.IntegerField(
        blank=True,
        null=True,
        help_text="Building status code (GSTAT)",
    )  # Indexed via composite (status_code, category_code)
    category_code = models.IntegerField(
        blank=True,
        null=True,
        db_index=True,
        help_text="Building category code (GKAT)",
    )
    class_code = models.IntegerField(
        blank=True,
        null=True,
        help_text="Building class code (GKLAS)",
    )

    # Construction
    construction_year = models.IntegerField(
        blank=True,
        null=True,
        db_index=True,
        help_text="Year of construction (GBAUJ)",
    )
    construction_month = models.IntegerField(
        blank=True,
        null=True,
        help_text="Month of construction (GBAUM)",
    )
    construction_period_code = models.IntegerField(
        blank=True,
        null=True,
        help_text="Construction period code (GBAUP)",
    )
    demolition_year = models.IntegerField(
        blank=True,
        null=True,
        help_text="Year of demolition (GABBJ)",
    )

    # Physical characteristics
    area_m2 = models.IntegerField(
        blank=True,
        null=True,
        help_text="Building footprint area in m² (GAREA)",
    )
    volume_m3 = models.IntegerField(
        blank=True,
        null=True,
        help_text="Building volume in m³ (GVOL)",
    )
    floors = models.IntegerField(
        blank=True,
        null=True,
        help_text="Number of floors above ground (GASTW)",
    )
    dwelling_count = models.IntegerField(
        blank=True,
        null=True,
        db_index=True,
        help_text="Number of dwellings (GANZWHG)",
    )

    # Energy - Primary heating system
    heating_system_1_code = models.IntegerField(
        blank=True,
        null=True,
        help_text="Primary heating system code (GWAERZH1)",
    )  # Indexed via composite (heating_system_1_code, energy_source_1_code)
    energy_source_1_code = models.IntegerField(
        blank=True,
        null=True,
        db_index=True,
        help_text="Primary energy source code (GENH1)",
    )

    # Energy - Secondary heating system
    heating_system_2_code = models.IntegerField(
        blank=True,
        null=True,
        help_text="Secondary heating system code (GWAERZH2)",
    )
    energy_source_2_code = models.IntegerField(
        blank=True,
        null=True,
        help_text="Secondary energy source code (GENH2)",
    )

    # Energy - Hot water
    hot_water_system_1_code = models.IntegerField(
        blank=True,
        null=True,
        help_text="Primary hot water system code (GWAERZW1)",
    )
    hot_water_energy_1_code = models.IntegerField(
        blank=True,
        null=True,
        help_text="Primary hot water energy source code (GENW1)",
    )

    # Metadata
    export_date = models.DateField(
        help_text="GWR export date",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "buildings"
        verbose_name = "Building"
        verbose_name_plural = "Buildings"
        indexes = [
            models.Index(fields=["canton", "municipality_id"]),
            models.Index(fields=["status_code", "category_code"]),
            # construction_year is indexed via db_index=True on the field
            models.Index(fields=["heating_system_1_code", "energy_source_1_code"]),
        ]

    def __str__(self):
        return f"Building {self.egid} ({self.municipality_name})"

    @property
    def has_coordinates(self) -> bool:
        """Check if building has valid coordinates."""
        return self.longitude is not None and self.latitude is not None


class Entrance(models.Model):
    """
    Building entrance with address information.

    Each entrance is identified by (EGID, EDID) combination.
    """

    building = models.ForeignKey(
        Building,
        on_delete=models.CASCADE,
        related_name="entrances",
        help_text="Parent building",
    )
    edid = models.IntegerField(
        help_text="Entrance ID within building (EDID)",
    )
    egaid = models.BigIntegerField(
        blank=True,
        null=True,
        help_text="Federal address ID (EGAID)",
    )

    # Address
    house_number = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        help_text="House number (DEINR)",
    )
    street_name = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        db_index=True,
        help_text="Street name (STRNAME)",
    )
    street_name_short = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        help_text="Short street name (STRNAMK)",
    )
    postal_code = models.CharField(
        max_length=10,
        blank=True,
        null=True,
        db_index=True,
        help_text="Postal code (DPLZ4)",
    )
    postal_locality = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        help_text="Postal locality name (DPLZNAME)",
    )

    # Entrance coordinates (if different from building)
    coord_east_lv95 = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        blank=True,
        null=True,
        help_text="Entrance LV95 East coordinate",
    )
    coord_north_lv95 = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        blank=True,
        null=True,
        help_text="Entrance LV95 North coordinate",
    )
    longitude = models.FloatField(
        blank=True,
        null=True,
        help_text="Entrance WGS84 longitude",
    )
    latitude = models.FloatField(
        blank=True,
        null=True,
        help_text="Entrance WGS84 latitude",
    )

    is_official_address = models.BooleanField(
        default=True,
        help_text="Is official address (DOFFADR)",
    )
    export_date = models.DateField(
        help_text="GWR export date",
    )

    class Meta:
        app_label = "buildings"
        verbose_name = "Entrance"
        verbose_name_plural = "Entrances"
        unique_together = [["building", "edid"]]
        # postal_code and street_name are indexed via db_index=True on the fields

    def __str__(self):
        parts = []
        if self.street_name:
            parts.append(self.street_name)
        if self.house_number:
            parts.append(self.house_number)
        if self.postal_code:
            parts.append(self.postal_code)
        if self.postal_locality:
            parts.append(self.postal_locality)
        return (
            ", ".join(parts) if parts else f"Entrance {self.building.egid}/{self.edid}"
        )

    @property
    def full_address(self) -> str:
        """Return the full formatted address."""
        parts = []
        if self.street_name:
            street = self.street_name
            if self.house_number:
                street = f"{street} {self.house_number}"
            parts.append(street)
        if self.postal_code or self.postal_locality:
            location = " ".join(filter(None, [self.postal_code, self.postal_locality]))
            parts.append(location)
        return ", ".join(parts)


class Dwelling(models.Model):
    """
    Dwelling unit within a building.

    Each dwelling is identified by (EGID, EWID) combination.
    """

    building = models.ForeignKey(
        Building,
        on_delete=models.CASCADE,
        related_name="dwellings",
        help_text="Parent building",
    )
    ewid = models.IntegerField(
        help_text="Dwelling ID within building (EWID)",
    )
    edid = models.IntegerField(
        blank=True,
        null=True,
        help_text="Entrance reference (EDID)",
    )

    # Dwelling identification
    dwelling_number = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        help_text="Dwelling number (WHGNR)",
    )
    physical_dwelling_number = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        help_text="Physical dwelling number (WEINR)",
    )

    # Attributes
    floor_code = models.IntegerField(
        blank=True,
        null=True,
        db_index=True,
        help_text="Floor code (WSTWK)",
    )
    status_code = models.IntegerField(
        db_index=True,
        help_text="Dwelling status code (WSTAT)",
    )
    area_m2 = models.IntegerField(
        blank=True,
        null=True,
        help_text="Dwelling area in m² (WAREA)",
    )
    room_count = models.IntegerField(
        blank=True,
        null=True,
        db_index=True,
        help_text="Number of rooms (WAZIM)",
    )
    kitchen_type_code = models.IntegerField(
        blank=True,
        null=True,
        help_text="Kitchen type code (WKCHE)",
    )

    # Construction
    construction_year = models.IntegerField(
        blank=True,
        null=True,
        help_text="Dwelling construction year (WBAUJ)",
    )
    demolition_year = models.IntegerField(
        blank=True,
        null=True,
        help_text="Dwelling demolition year (WABBJ)",
    )

    # Other
    is_multi_dwelling = models.BooleanField(
        blank=True,
        null=True,
        help_text="Is multi-generation dwelling (WMEHRG)",
    )
    export_date = models.DateField(
        help_text="GWR export date",
    )

    class Meta:
        app_label = "buildings"
        verbose_name = "Dwelling"
        verbose_name_plural = "Dwellings"
        unique_together = [["building", "ewid"]]
        # room_count and floor_code are indexed via db_index=True on the fields

    def __str__(self):
        rooms = f"{self.room_count} rooms" if self.room_count else "unknown rooms"
        return f"Dwelling {self.building.egid}/{self.ewid} ({rooms})"


class Code(models.Model):
    """
    Reference table for GWR code values.

    Stores code meanings in German, French, and Italian.
    """

    code_type = models.CharField(
        max_length=20,
        db_index=True,
        help_text="Code type (CMERKM), e.g., GSTAT, GKAT",
    )
    code_value = models.IntegerField(
        help_text="Code value (CECODID)",
    )

    # Descriptions
    description_de = models.CharField(
        max_length=200,
        blank=True,
        null=True,
        help_text="German description (CODTXTLD)",
    )
    description_short_de = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        help_text="German short description (CODTXTKD)",
    )
    description_fr = models.CharField(
        max_length=200,
        blank=True,
        null=True,
        help_text="French description (CODTXTLF)",
    )
    description_short_fr = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        help_text="French short description (CODTXTKF)",
    )
    description_it = models.CharField(
        max_length=200,
        blank=True,
        null=True,
        help_text="Italian description (CODTXTLI)",
    )
    description_short_it = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        help_text="Italian short description (CODTXTKI)",
    )

    class Meta:
        app_label = "buildings"
        verbose_name = "Code"
        verbose_name_plural = "Codes"
        unique_together = [["code_type", "code_value"]]
        indexes = [
            models.Index(fields=["code_type"]),
        ]

    def __str__(self):
        desc = self.description_short_de or self.description_de or ""
        return f"{self.code_type}:{self.code_value} - {desc}"

    def get_description(self, language: str = "de") -> str:
        """Get description in specified language."""
        lang_map = {
            "de": self.description_de,
            "fr": self.description_fr,
            "it": self.description_it,
        }
        return lang_map.get(language, self.description_de) or ""
