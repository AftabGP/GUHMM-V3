"""Tests for Pydantic v2 model validation."""

import pytest
from pydantic import ValidationError

from guhmm.core.enums import InstitutionType, Jurisdiction, ParameterType, RelationshipType
from guhmm.core.models import Institution, LegalBasis, Parameter, Relationship


class TestInstitutionModel:
    def _gsib(self, **overrides) -> dict:
        base = dict(
            name="Test Bank",
            acronym="TST",
            institution_type=InstitutionType.G_SIB,
            tier=6,
            jurisdiction=Jurisdiction("US"),
            is_gsib=True,
            gsib_bucket=2,
        )
        base.update(overrides)
        return base

    def test_valid_gsib(self):
        inst = Institution(**self._gsib())
        assert inst.acronym == "TST"
        assert inst.is_gsib is True
        assert inst.gsib_bucket == 2

    def test_gsib_requires_bucket(self):
        with pytest.raises(ValidationError, match="G-SIBs must have a gsib_bucket"):
            Institution(**self._gsib(gsib_bucket=None))

    def test_valid_lei(self):
        inst = Institution(**self._gsib(lei="7H6GLXDRUGQFU57RNE97"))
        assert inst.lei == "7H6GLXDRUGQFU57RNE97"

    def test_invalid_lei_too_short(self):
        with pytest.raises(ValidationError, match="LEI must be 20"):
            Institution(**self._gsib(lei="TOOSHORT"))

    def test_invalid_lei_lowercase(self):
        with pytest.raises(ValidationError, match="LEI must be 20"):
            Institution(**self._gsib(lei="7h6glxdrugqfu57rne97"))

    def test_valid_bic_8char(self):
        inst = Institution(**self._gsib(bic="CHASUS33"))
        assert inst.bic == "CHASUS33"

    def test_valid_bic_11char(self):
        inst = Institution(**self._gsib(bic="CHASUS33XXX"))
        assert inst.bic == "CHASUS33XXX"

    def test_invalid_bic(self):
        with pytest.raises(ValidationError, match="BIC must be 8 or 11"):
            Institution(**self._gsib(bic="BAD"))

    def test_tier_bounds(self):
        with pytest.raises(ValidationError):
            Institution(**self._gsib(tier=0))
        with pytest.raises(ValidationError):
            Institution(**self._gsib(tier=18))

    def test_non_gsib_no_bucket_required(self):
        inst = Institution(
            name="Central Bank",
            acronym="CB",
            institution_type=InstitutionType.CENTRAL_BANK,
            tier=3,
            jurisdiction=Jurisdiction("US"),
        )
        assert inst.gsib_bucket is None

    def test_uuid_auto_generated(self):
        a = Institution(**self._gsib(acronym="A1"))
        b = Institution(**self._gsib(acronym="A2"))
        assert a.id != b.id
        assert len(a.id) == 36  # UUID format


class TestParameterModel:
    def test_valid_parameter(self):
        p = Parameter(
            name="CET1 minimum ratio",
            value="4.5",
            unit="percent",
            parameter_type=ParameterType("capital_ratio"),
            jurisdiction=Jurisdiction("INTL"),
        )
        assert p.name == "CET1 minimum ratio"

    def test_value_as_float(self):
        p = Parameter(
            name="Risk weight",
            value=0.0,
            unit="decimal",
            parameter_type=ParameterType("capital_ratio"),
            jurisdiction=Jurisdiction("US"),
        )
        assert p.value == 0.0


class TestRelationshipModel:
    def test_valid_relationship(self):
        rel = Relationship(
            source_acronym="JPM",
            target_acronym="FED",
            relationship_type=RelationshipType("supervises"),
        )
        assert rel.source_acronym == "JPM"

    def test_no_self_reference(self):
        with pytest.raises(ValidationError, match="Self-referencing"):
            Relationship(
                source_acronym="JPM",
                target_acronym="JPM",
                relationship_type=RelationshipType("supervises"),
            )

    def test_with_value(self):
        rel = Relationship(
            source_acronym="JPM_SD",
            target_acronym="LCH_LTD",
            relationship_type=RelationshipType("clears_derivatives_through"),
            value=1234567.89,
        )
        assert rel.value == pytest.approx(1234567.89)


class TestLegalBasisModel:
    def test_valid_legal_basis(self):
        lb = LegalBasis(
            name="Basel III",
            citation="Basel III: A Global Regulatory Framework",
            document_type="soft_law",
            jurisdiction=Jurisdiction("INTL"),
        )
        assert lb.name == "Basel III"
        assert lb.citation is not None
