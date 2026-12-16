import django_tables2 as tables
from django import forms
from django.contrib.humanize.templatetags.humanize import intcomma
from django.middleware.csrf import get_token
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.utils.translation import gettext_lazy as _
from django_filters import CharFilter, DateFilter, FilterSet

from .functions import format_unit_price
from .models import (
    NUTRITION_STRUCTURE,
    Article,
    DailyMenu,
    DailyMenuRecipe,
    Menu,
    MenuRecipe,
    Recipe,
    RecipeArticle,
    StockIssue,
    StockIssueArticle,
    StockReceipt,
    StockReceiptArticle,
)
from .permissions import Roles, user_has_any_role
from .utils import get_currency

table_attributes = {
    "class": "table table-striped table-borderless table-hover table-sm",
    "thead": {"class": "table-secondary"},
}

LABEL_EDIT = _("Upravit")
LABEL_HISTORY = _("Historie")
LABEL_DELETE = _("Vymazat")
LABEL_SHOW_INGREDIENTS = _("Zobrazit ingredience")
LABEL_SHOW_RECIPES = _("Zobrazit recepty")
LABEL_NOTE = _("Poznámka")
LABEL_SHOW_ARTICLES = _("Zobrazit zboží")
LABEL_REFRESH = _("Aktualizovat")
LABEL_ISSUE = _("Vyskladnit")
LABEL_RECEIPT = _("Naskladnit")
LABEL_CHANGE_UNIT = _("Změnit jednotku")


def render_nutrition_facts(totals, is_total=False, missing=None):
    def nutrition_item(field_name):
        field = Article._meta.get_field(field_name)
        return {
            "label": field.verbose_name,
            "value": intcomma(f"{totals[field_name]:.1f}"),
            "unit": "kJ" if field_name == "energy" else "g",
        }

    standalone = []
    grouped = []
    for parent_name, child_names in NUTRITION_STRUCTURE:
        group = {
            "parent": nutrition_item(parent_name),
            "children": [nutrition_item(name) for name in child_names],
        }
        (grouped if child_names else standalone).append(group)

    return mark_safe(
        render_to_string(
            "kitchen/recipe/_nutrition_facts.html",
            {
                "columns": (standalone, grouped),
                "is_total": is_total,
                "missing": missing,
            },
        )
    )


def has_negative_stock(record):
    return record.on_stock < 0 or (record.total_price or 0) < 0


class ArticleTable(tables.Table):
    average_price = tables.Column(
        verbose_name=_("Průměrná jednotková cena s DPH"), orderable=False
    )
    allergens = tables.TemplateColumn(
        """{{record.display_allergens}}""", verbose_name=_("Alergeny"), orderable=False
    )
    change = tables.Column(empty_values=(), verbose_name=_("Akce"), orderable=False)

    @staticmethod
    def is_stockkeeper(user):
        return user_has_any_role(user, Roles.STOCKKEEPER)

    def before_render(self, request):
        if not self.is_stockkeeper(request.user):
            self.columns.hide("total_price")

    @staticmethod
    def render_article(value, record):
        if has_negative_stock(record):
            value = format_html(
                '<span title="{}">&#9888;</span> {}',
                _("Záporný stav nebo cena na skladu"),
                value,
            )
        if record.nutrition_needs_piece_weight:
            return format_html(
                '{} <span class="badge text-bg-warning">{}</span>',
                value,
                _("chybí hmotnost kusu"),
            )
        return value

    def render_change(self, record):
        edit_url = reverse("kitchen:updateArticle", args=[record.id])
        unit_url = reverse("kitchen:changeArticleUnit", args=[record.id])
        links = [
            f'<a href="{edit_url}">{LABEL_EDIT}</a>',
            f'<a href="{unit_url}">{LABEL_CHANGE_UNIT}</a>',
        ]

        user = getattr(self, "request", None).user if hasattr(self, "request") else None
        if user and self.is_stockkeeper(user):
            history_url = reverse("kitchen:showArticleHistory", args=[record.id])
            delete_url = reverse("kitchen:deleteArticle", args=[record.id])
            links.extend(
                [
                    f'<a href="{history_url}">{LABEL_HISTORY}</a>',
                    f'<a href="{delete_url}">{LABEL_DELETE}</a>',
                ]
            )

        return mark_safe(" | ".join(links))

    class Meta:
        model = Article
        template_name = "django_tables2/bootstrap5.html"
        attrs = table_attributes
        row_attrs = {
            "class": lambda record: "table-danger" if has_negative_stock(record) else ""
        }
        fields = (
            "article",
            "on_stock",
            "min_on_stock",
            "average_price",
            "total_price",
            "allergens",
            "comment",
            "change",
        )

    @staticmethod
    def render_average_price(value, record):
        return f"{format_unit_price(value)} {get_currency()} / {record.unit}"

    @staticmethod
    def render_total_price(value):
        return f"{intcomma(value)} {get_currency()}"

    @staticmethod
    def render_on_stock(value, record):
        return f"{value} {record.unit}"

    @staticmethod
    def render_min_on_stock(value, record):
        return f"{value} {record.unit}"


class ArticleFilter(FilterSet):
    article = CharFilter(lookup_expr="icontains")

    class Meta:
        model = Article
        fields = ("article",)


class RecipeTable(tables.Table):
    total_recipe_articles_price = tables.Column(
        verbose_name=_("Cena receptu s DPH"), orderable=False
    )
    allergens = tables.Column(
        verbose_name=_("Alergeny"), empty_values=(), orderable=False
    )
    change = tables.Column(empty_values=(), verbose_name=_("Akce"), orderable=False)

    def render_change(self, record):
        edit_url = reverse("kitchen:updateRecipe", args=[record.id])
        articlelist_url = reverse("kitchen:showRecipeArticles", args=[record.id])
        delete_url = reverse("kitchen:deleteRecipe", args=[record.id])
        pdf_url = reverse("kitchen:printRecipe", args=[record.id])
        return mark_safe(
            f'<a href="{edit_url}">{LABEL_EDIT}</a> | '
            f'<a href="{articlelist_url}">{LABEL_SHOW_INGREDIENTS}</a> | '
            f'<a href="{delete_url}">{LABEL_DELETE}</a> | '
            f'<a href="{pdf_url}">PDF</a>'
        )

    class Meta:
        model = Recipe
        template_name = "django_tables2/bootstrap5.html"
        attrs = table_attributes
        fields = (
            "recipe",
            "norm_amount",
            "total_recipe_articles_price",
            "allergens",
            "change",
        )

    @staticmethod
    def render_total_recipe_articles_price(value):
        return f"{intcomma(round(value, 0))} {get_currency()}"

    @staticmethod
    def render_allergens(record):
        return record.allergens()


class RecipeFilter(FilterSet):
    recipe = CharFilter(lookup_expr="icontains")

    class Meta:
        model = Recipe
        fields = ("recipe",)


class RecipeArticleTable(tables.Table):
    @staticmethod
    def render_article(value, record):
        if not isinstance(record, RecipeArticle):
            return value
        override = record.edible_percent_override
        share = record.article.edible_percent if override is None else override
        if override is None and share == 100:
            return value
        label = _("Výjimka") if override is not None else ""
        return format_html(
            '{} <span class="badge text-bg-secondary" title="{}">{}{}</span>',
            value, _("Jedlý podíl (%)"), f"{label} " if label else "", f"{share} %",
        )

    # average_price = tables.Column(accessor="article.average_price", verbose_name="Průměrná jednotková cena s DPH")
    total_average_price = tables.Column(
        verbose_name=_("Celková cena s DPH"), orderable=False
    )
    nutrition = tables.Column(
        empty_values=(), verbose_name=_("Výživové údaje na 1 porci"), orderable=False
    )
    change = tables.Column(empty_values=(), verbose_name=_("Akce"), orderable=False)

    def __init__(
        self,
        *args,
        nutrition_per_portion=None,
        total_average_price=None,
        nutrition_missing=None,
        **kwargs,
    ):
        self.nutrition_per_portion = nutrition_per_portion
        self.total_average_price = total_average_price
        self.nutrition_missing = nutrition_missing
        super().__init__(*args, **kwargs)

    def get_bottom_pinned_data(self):
        if self.nutrition_per_portion is None:
            return None
        return [
            {
                "article": _("Celkem"),
                "total_average_price": self.total_average_price,
                "nutrition_per_portion": self.nutrition_per_portion,
                "nutrition_missing": self.nutrition_missing,
            }
        ]

    def render_change(self, record):
        if not isinstance(record, RecipeArticle):
            return ""
        edit_url = reverse("kitchen:updateRecipeArticle", args=[record.id])
        unit_url = reverse("kitchen:changeRecipeArticleUnit", args=[record.id])
        delete_url = reverse("kitchen:deleteRecipeArticle", args=[record.id])
        return mark_safe(
            f'<a href="{edit_url}">{LABEL_EDIT}</a> | '
            f'<a href="{unit_url}">{LABEL_CHANGE_UNIT}</a> | '
            f'<a href="{delete_url}">{LABEL_DELETE}</a>'
        )

    class Meta:
        model = RecipeArticle
        template_name = "django_tables2/bootstrap5.html"
        attrs = table_attributes
        pinned_row_attrs = {"class": "table-secondary fw-bold"}
        fields = (
            "article",
            "amount",
            "total_average_price",
            "nutrition",
            "change",
        )

    @staticmethod
    def render_amount(value, record):
        return f"{value} {record.unit}"

    @staticmethod
    def render_average_price(value, record):
        return f"{format_unit_price(value)} {get_currency()} / {record.article.unit}"

    @staticmethod
    def render_total_average_price(value, record):
        if isinstance(record, RecipeArticle):
            return f"{format_unit_price(value)} {get_currency()}"
        return f"{intcomma(round(value, 0))} {get_currency()}"

    @staticmethod
    def render_nutrition(record):
        if isinstance(record, RecipeArticle):
            if record.nutrition_incomplete:
                return "-"
            return render_nutrition_facts(record.nutrition_per_portion)
        return render_nutrition_facts(
            record["nutrition_per_portion"],
            is_total=True,
            missing=record.get("nutrition_missing"),
        )


class DailyMenuTable(tables.Table):
    recipe_count = tables.Column(verbose_name=_("Počet porcí"), empty_values=())
    nutrition = tables.Column(
        empty_values=(), verbose_name=_("Výživové údaje na 1 porci"), orderable=False
    )
    change = tables.Column(empty_values=(), verbose_name=_("Akce"), orderable=False)

    def render_change(self, record):
        edit_url = reverse("kitchen:updateDailyMenu", args=[record.id])
        recipelist_url = reverse("kitchen:showDailyMenuRecipes", args=[record.id])
        delete_url = reverse("kitchen:deleteDailyMenu", args=[record.id])
        return mark_safe(
            f'<a href="{edit_url}">{LABEL_EDIT}</a> | '
            f'<a href="{recipelist_url}">{LABEL_SHOW_RECIPES}</a> | '
            f'<a href="{delete_url}">{LABEL_DELETE}</a>'
        )

    class Meta:
        model = DailyMenu
        # date + meal_group + meal_type is unique, so paging cannot repeat or skip rows
        order_by = ("-date", "meal_group", "meal_type")
        template_name = "django_tables2/bootstrap5.html"
        attrs = table_attributes
        fields = (
            "date",
            "meal_group",
            "meal_type",
            "recipe_count",
            "nutrition",
            "change",
        )

    @staticmethod
    def render_recipe_count(record):
        value = getattr(record, "recipe_count", None)
        return value if value is not None else "-"

    @staticmethod
    def render_nutrition(record):
        return render_nutrition_facts(
            record.nutrition_per_portion,
            is_total=True,
            missing=record.nutrition_missing_articles,
        )


class DailyMenuFilter(FilterSet):
    date = DateFilter(
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={
                "class": "form-control",
                "placeholder": _("Vyber datum"),
                "type": "date",
            },
        ),
    )

    class Meta:
        model = DailyMenu
        fields = ("date",)


class DailyMenuRecipeTable(tables.Table):
    recipe = tables.Column(
        linkify=lambda record: (
            record.recipe.get_absolute_url()
            if isinstance(record, DailyMenuRecipe)
            else None
        )
    )
    nutrition = tables.Column(
        empty_values=(), verbose_name=_("Výživové údaje na 1 porci"), orderable=False
    )
    change = tables.Column(empty_values=(), verbose_name=_("Akce"), orderable=False)

    def __init__(
        self, *args, nutrition_per_portion=None, nutrition_missing=None, **kwargs
    ):
        self.nutrition_per_portion = nutrition_per_portion
        self.nutrition_missing = nutrition_missing
        super().__init__(*args, **kwargs)

    def get_bottom_pinned_data(self):
        if self.nutrition_per_portion is None:
            return None
        return [
            {
                "recipe": _("Celkem"),
                "nutrition_per_portion": self.nutrition_per_portion,
                "nutrition_missing": self.nutrition_missing,
            }
        ]

    def render_change(self, record):
        if not isinstance(record, DailyMenuRecipe):
            return ""
        edit_url = reverse("kitchen:updateDailyMenuRecipe", args=[record.id])
        delete_url = reverse("kitchen:deleteDailyMenuRecipe", args=[record.id])
        return mark_safe(
            f'<a href="{edit_url}">{LABEL_EDIT}</a> | '
            f'<a href="{delete_url}">{LABEL_DELETE}</a>'
        )

    class Meta:
        model = DailyMenuRecipe
        template_name = "django_tables2/bootstrap5.html"
        attrs = table_attributes
        pinned_row_attrs = {"class": "table-secondary fw-bold"}
        fields = ("recipe", "amount", "nutrition", "change")

    @staticmethod
    def render_nutrition(record):
        if isinstance(record, DailyMenuRecipe):
            return render_nutrition_facts(
                record.nutrition_per_portion,
                missing=record.nutrition_missing_articles,
            )
        return render_nutrition_facts(
            record["nutrition_per_portion"],
            is_total=True,
            missing=record.get("nutrition_missing"),
        )


class MenuTable(tables.Table):
    rc = tables.Column(verbose_name=_("Počet receptů"), empty_values=())
    change = tables.Column(empty_values=(), verbose_name=_("Akce"), orderable=False)

    def render_change(self, record):
        edit_url = reverse("kitchen:updateMenu", args=[record.id])
        recipelist_url = reverse("kitchen:showMenuRecipes", args=[record.id])
        delete_url = reverse("kitchen:deleteMenu", args=[record.id])
        return mark_safe(
            f'<a href="{edit_url}">{LABEL_EDIT}</a> | '
            f'<a href="{recipelist_url}">{LABEL_SHOW_RECIPES}</a> | '
            f'<a href="{delete_url}">{LABEL_DELETE}</a>'
        )

    class Meta:
        model = Menu
        template_name = "django_tables2/bootstrap5.html"
        attrs = table_attributes
        fields = ("menu", "meal_type", "rc", "comment", "change")

    @staticmethod
    def render_rc(record):
        return record.recipe_count


class MenuRecipeTable(tables.Table):
    recipe = tables.Column(linkify=True)
    change = tables.Column(empty_values=(), verbose_name=_("Akce"), orderable=False)

    def render_change(self, record):
        edit_url = reverse("kitchen:updateMenuRecipe", args=[record.id])
        delete_url = reverse("kitchen:deleteMenuRecipe", args=[record.id])
        return mark_safe(
            f'<a href="{edit_url}">{LABEL_EDIT}</a> | '
            f'<a href="{delete_url}">{LABEL_DELETE}</a>'
        )

    class Meta:
        model = MenuRecipe
        template_name = "django_tables2/bootstrap5.html"
        attrs = table_attributes
        fields = ("recipe", "amount", "change")


class StockIssueTable(tables.Table):
    total_price = tables.Column(verbose_name=_("Celková cena s DPH"), orderable=False)
    change = tables.Column(empty_values=(), verbose_name=_("Akce"), orderable=False)

    def render_change(self, record):
        links = [
            f'<a href="{reverse("kitchen:updateStockIssue", args=[record.id])}">{LABEL_NOTE}</a>',
            f'<a href="{reverse("kitchen:showStockIssueArticles", args=[record.id])}">{LABEL_SHOW_ARTICLES}</a>',
        ]

        user = getattr(self, "request", None).user if hasattr(self, "request") else None
        if user and user_has_any_role(user, Roles.STOCKKEEPER):
            links.append(
                format_html(
                    '<form method="post" action="{}" class="d-inline">'
                    '<input type="hidden" name="csrfmiddlewaretoken" value="{}">'
                    '<button type="submit" class="btn btn-link p-0 align-baseline">{}</button>'
                    "</form>",
                    reverse("kitchen:refreshStockIssue", args=[record.id]),
                    get_token(self.request),
                    LABEL_REFRESH,
                )
            )
            links.append(
                f'<a href="{reverse("kitchen:approveStockIssue", args=[record.id])}">{LABEL_ISSUE}</a>'
            )

        links.extend(
            [
                f'<a href="{reverse("kitchen:deleteStockIssue", args=[record.id])}">{LABEL_DELETE}</a>',
                f'<a href="{reverse("kitchen:printStockIssue", args=[record.id])}">PDF</a>',
            ]
        )
        return mark_safe(" | ".join(links))

    class Meta:
        model = StockIssue
        template_name = "django_tables2/bootstrap5.html"
        attrs = table_attributes
        fields = (
            "created",
            "user_created",
            "approved",
            "date_approved",
            "user_approved",
            "total_price",
            "comment",
            "change",
        )

    @staticmethod
    def render_total_price(value):
        return f"{intcomma(intcomma(value))} {get_currency()}"

    @staticmethod
    def render_created(value):
        return value.strftime("%d.%m.%Y")


class StockIssueFilter(FilterSet):
    created = DateFilter(
        lookup_expr="contains",
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={
                "class": "form-control",
                "placeholder": _("Vyber datum"),
                "type": "date",
            },
        ),
    )

    class Meta:
        model = StockIssue
        fields = ("approved", "created", "user_approved")


class StockIssueArticleTable(tables.Table):
    total_average_price_with_vat = tables.Column(
        verbose_name=_("Celková cena s DPH"), orderable=False
    )
    change = tables.Column(empty_values=(), verbose_name=_("Akce"), orderable=False)

    def render_change(self, record):
        edit_url = reverse("kitchen:updateStockIssueArticle", args=[record.id])
        delete_url = reverse("kitchen:deleteStockIssueArticle", args=[record.id])
        return mark_safe(
            f'<a href="{edit_url}">{LABEL_EDIT}</a> | '
            f'<a href="{delete_url}">{LABEL_DELETE}</a>'
        )

    class Meta:
        model = StockIssueArticle
        template_name = "django_tables2/bootstrap5.html"
        attrs = table_attributes
        fields = (
            "article",
            "amount",
            "average_unit_price",
            "total_average_price_with_vat",
            "change",
        )

    @staticmethod
    def render_amount(value, record):
        return f"{value} {record.unit}"

    @staticmethod
    def render_average_unit_price(value, record):
        return f"{format_unit_price(value)} {get_currency()} / {record.article.unit}"

    @staticmethod
    def render_total_average_price_with_vat(value):
        return f"{intcomma(value)} {get_currency()}"


class StockReceiptTable(tables.Table):
    total_price = tables.Column(verbose_name=_("Celková cena s DPH"), orderable=False)
    change = tables.Column(empty_values=(), verbose_name=_("Akce"), orderable=False)

    def render_change(self, record):
        edit_url = reverse("kitchen:updateStockReceipt", args=[record.id])
        articlelist_url = reverse("kitchen:showStockReceiptArticles", args=[record.id])
        approve_url = reverse("kitchen:approveStockReceipt", args=[record.id])
        delete_url = reverse("kitchen:deleteStockReceipt", args=[record.id])
        pdf_url = reverse("kitchen:printStockReceipt", args=[record.id])
        return mark_safe(
            f'<a href="{edit_url}">{LABEL_EDIT}</a> | '
            f'<a href="{articlelist_url}">{LABEL_SHOW_ARTICLES}</a> | '
            f'<a href="{approve_url}">{LABEL_RECEIPT}</a> | '
            f'<a href="{delete_url}">{LABEL_DELETE}</a> | '
            f'<a href="{pdf_url}">PDF</a>'
        )

    class Meta:
        model = StockReceipt
        template_name = "django_tables2/bootstrap5.html"
        attrs = table_attributes
        fields = (
            "date_created",
            "user_created",
            "approved",
            "date_approved",
            "user_approved",
            "total_price",
            "comment",
            "change",
        )

    @staticmethod
    def render_total_price(value):
        return f"{intcomma(value)} {get_currency()}"


class StockReceiptFilter(FilterSet):
    date_created = DateFilter(
        lookup_expr="contains",
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={
                "class": "form-control",
                "placeholder": _("Vyber datum"),
                "type": "date",
            },
        ),
    )

    class Meta:
        model = StockReceipt
        fields = (
            "date_created",
            "user_created",
        )


class StockReceiptArticleTable(tables.Table):
    price_with_vat = tables.Column(
        verbose_name=_("Jednotková cena s DPH"), orderable=False
    )
    total_price_with_vat = tables.Column(
        verbose_name=_("Celková cena s DPH"), orderable=False
    )
    change = tables.Column(empty_values=(), verbose_name=_("Akce"), orderable=False)

    def render_change(self, record):
        edit_url = reverse("kitchen:updateStockReceiptArticle", args=[record.id])
        delete_url = reverse("kitchen:deleteStockReceiptArticle", args=[record.id])
        return mark_safe(
            f'<a href="{edit_url}">{LABEL_EDIT}</a> | '
            f'<a href="{delete_url}">{LABEL_DELETE}</a>'
        )

    class Meta:
        model = StockReceiptArticle
        template_name = "django_tables2/bootstrap5.html"
        attrs = table_attributes
        fields = (
            "article",
            "amount",
            "price_without_vat",
            "vat",
            "price_with_vat",
            "total_price_with_vat",
            "change",
        )

    @staticmethod
    def render_amount(value, record):
        return f"{value} {record.unit}"

    @staticmethod
    def render_price_without_vat(value):
        return f"{format_unit_price(value)} {get_currency()}"

    @staticmethod
    def render_price_with_vat(value):
        return f"{format_unit_price(value)} {get_currency()}"

    @staticmethod
    def render_total_price_with_vat(value):
        return f"{intcomma(value)} {get_currency()}"
