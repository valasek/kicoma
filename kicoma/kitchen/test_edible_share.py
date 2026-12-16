from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import translation
from tablib import Dataset

from .admin import ArticleResource, RecipeArticleResource
from .forms import ArticleForm, RecipeArticleForm
from .models import Article, Recipe, RecipeArticle
from .test_unit_change import make_user


class EdibleShareTests(TestCase):
    def setUp(self):
        self.article = Article.objects.create(
            article="Kuře", unit="kg", protein=10, edible_percent=60,
            on_stock=10, total_price=500,
        )
        self.recipe = Recipe.objects.create(recipe="Rizoto", norm_amount=4)
        self.line = RecipeArticle.objects.create(
            article=self.article, recipe=self.recipe, amount=2, unit="kg"
        )

    def test_only_nutrition_changes(self):
        price = self.line.total_average_price
        self.assertEqual(self.recipe.nutrition_totals["protein"], 120)
        self.assertEqual(self.recipe.nutrition_per_portion["protein"], 30)
        self.article.edible_percent = 90
        self.article.save()
        self.assertEqual(self.recipe.nutrition_per_portion["protein"], 45)
        for override in (0, 100):
            self.line.edible_percent_override = override
            self.line.save()
            self.assertEqual(self.recipe.nutrition_totals["protein"], 2 * override)
            self.assertEqual(self.line.total_average_price, price)
        self.article.refresh_from_db()
        self.assertEqual((self.article.on_stock, self.article.total_price), (10, 500))

    def test_units(self):
        self.line.unit = "ml"
        self.line.amount = Decimal(500)
        self.line.edible_percent_override = 50
        self.assertEqual(self.line.nutrition_factor, Decimal("2.5"))
        self.line.unit = "ks"
        self.line.amount = Decimal(2)
        self.article.piece_weight = Decimal(50)
        self.article.piece_weight_unit = "g"
        self.line.edible_percent_override = 75
        self.assertEqual(self.line.nutrition_factor, Decimal("0.75"))

    def test_zero_on_card_and_positive_override(self):
        advisor = make_user("advisor", ["nutrition_advisor"])
        data = dict(article="Pepř", unit="ks", energy=5, edible_percent=0)
        form = ArticleForm(data, user=advisor)
        self.assertTrue(form.is_valid(), form.errors)
        pepper = form.save()
        self.assertFalse(pepper.nutrition_needs_piece_weight)
        self.assertFalse(ArticleForm(dict(data, article="List", piece_weight=2), user=advisor).is_valid())
        line = RecipeArticle.objects.create(recipe=self.recipe, article=pepper, amount=1, unit="ks")
        self.assertEqual(self.recipe.nutrition_missing_articles, [])
        line.edible_percent_override = 100
        line.save()
        self.assertEqual(self.recipe.nutrition_missing_articles, ["Pepř"])
        self.assertEqual(pepper.history.latest().edible_percent, 0)

    def test_limits(self):
        advisor = make_user("advisor", ["nutrition_advisor"])
        for value in ("0", "62", "100", "-1", "101", "62.5", "62,5"):
            expected = value in ("0", "62", "100")
            card = ArticleForm(dict(article="A", unit="g", edible_percent=value), user=advisor)
            line = RecipeArticleForm(dict(article=self.article.pk, amount=1, unit="kg", edible_percent_override=value))
            self.assertEqual(card.is_valid(), expected, (value, card.errors))
            self.assertEqual(line.is_valid(), expected, (value, line.errors))
        with self.assertRaises(IntegrityError), transaction.atomic():
            Article.objects.update(edible_percent=101)
        with self.assertRaises(IntegrityError), transaction.atomic():
            RecipeArticle.objects.update(edible_percent_override=-1)

    def test_roles_and_clearing_override(self):
        url = reverse("kitchen:updateRecipeArticle", args=[self.line.pk])
        for role in ("stockkeeper", "cook", "nutrition_advisor", "admin"):
            user = make_user(role, [role])
            self.client.force_login(user)
            self.assertEqual("edible_percent" in ArticleForm(user=user).fields,
                             role in ("nutrition_advisor", "admin"))
            for value in ("0", ""):
                response = self.client.post(url, dict(article=self.article.pk, unit="kg", amount=2,
                                                      edible_percent_override=value))
                self.line.refresh_from_db()
                if role == "stockkeeper":
                    self.assertEqual(response.status_code, 403)
                    self.assertIsNone(self.line.edible_percent_override)
                else:
                    self.assertEqual(response.status_code, 302)
                    self.assertEqual(self.line.edible_percent_override, 0 if value else None)

    def test_stock_import_preserves_share(self):
        resource = ArticleResource()
        data = resource.export()
        self.assertNotIn("edible_percent", data.headers)
        data.append_col([0], header="edible_percent")
        result = resource.import_data(Dataset().load(data.xlsx, format="xlsx"), raise_errors=True)
        self.assertFalse(result.has_validation_errors())
        self.article.refresh_from_db()
        self.assertEqual(self.article.edible_percent, 60)

    def test_invalid_percentage_does_not_require_piece_weight(self):
        advisor = make_user("advisor", ["nutrition_advisor"])
        for value in ("", "62.5", "-1", "101"):
            form = ArticleForm(
                dict(article="Pepř", unit="ks", energy=5, edible_percent=value),
                user=advisor,
            )
            self.assertEqual(set(form.errors), {"edible_percent"})

    def test_card_edit_permissions(self):
        for name, roles in (
            ("advisor", ["nutrition_advisor"]),
            ("both", ["stockkeeper", "nutrition_advisor"]),
            ("root", []),
        ):
            self.client.force_login(make_user(name, roles, superuser=name == "root"))
            for share in (0, 62):
                response = self.client.post(
                    reverse("kitchen:updateArticle", args=[self.article.pk]),
                    dict(article=self.article.article, on_stock=10, min_on_stock=0,
                         total_price=500, edible_percent=share),
                )
                self.assertEqual(response.status_code, 302)
                self.article.refresh_from_db()
                self.assertEqual(self.article.edible_percent, share)

    def test_stockkeeper_post_cannot_change_share(self):
        self.client.force_login(make_user("keeper", ["stockkeeper"]))
        response = self.client.post(
            reverse("kitchen:updateArticle", args=[self.article.pk]),
            dict(article=self.article.article, on_stock=10, min_on_stock=0,
                 total_price=500, edible_percent=0),
        )
        self.assertEqual(response.status_code, 302)
        self.article.refresh_from_db()
        self.assertEqual(self.article.edible_percent, 60)

    def test_only_missing_consumed_pieces_are_listed(self):
        self.client.force_login(make_user("advisor", ["nutrition_advisor"]))
        for name, share in (("List", 0), ("Vejce", 100)):
            item = Article.objects.create(article=name, unit="ks")
            RecipeArticle.objects.create(
                recipe=self.recipe, article=item, unit="ks", amount=1,
                edible_percent_override=share,
            )
        response = self.client.get(reverse("kitchen:showRecipeArticles", args=[self.recipe.pk]))
        self.assertEqual(self.recipe.nutrition_missing_articles, ["Vejce"])
        self.assertContains(response, "chybí hmotnost kusu: Vejce")
        for url, pk in (("createRecipeArticle", self.recipe.pk), ("updateRecipeArticle", self.line.pk)):
            response = self.client.get(reverse("kitchen:" + url, args=[pk]))
            self.assertContains(response, 'data-edible="60"')
            self.assertContains(response, 'name="edible_percent_override"')
            self.assertContains(response, 'data-edible-zero')
            if url == "updateRecipeArticle":
                self.assertContains(response, "<strong>60 %</strong>")

    def test_recipe_excel_round_trip(self):
        resource = RecipeArticleResource()
        for share in (None, 0, 62, 100):
            RecipeArticle.objects.update(edible_percent_override=share)
            data = Dataset().load(resource.export().xlsx, format="xlsx")
            self.assertEqual(data.dict[0]["edible_percent_override"], share)
            RecipeArticle.objects.update(edible_percent_override=75)
            resource.import_data(data, raise_errors=True)
            self.line.refresh_from_db()
            self.assertEqual(self.line.edible_percent_override, share)
        for invalid in (-1, 62.5, 101):
            row = list(data[0])
            row[data.headers.index("edible_percent_override")] = invalid
            data[0] = row
            result = resource.import_data(data)
            self.assertTrue(result.has_validation_errors())
        self.line.refresh_from_db()
        self.assertEqual(self.line.edible_percent_override, 100)

    def test_recipe_excel_new_row_and_legacy_file(self):
        resource = RecipeArticleResource()
        RecipeArticle.objects.update(edible_percent_override=0)
        data = Dataset().load(resource.export().xlsx, format="xlsx")
        RecipeArticle.objects.all().delete()
        resource.import_data(data, raise_errors=True)
        self.assertEqual(RecipeArticle.objects.get().edible_percent_override, 0)
        del data["edible_percent_override"]
        resource.import_data(data, raise_errors=True)
        self.assertEqual(RecipeArticle.objects.get().edible_percent_override, 0)

    def test_recipe_import_access(self):
        from django.contrib import admin
        from django.test import RequestFactory

        request = RequestFactory().get("/")
        model_admin = admin.site._registry[RecipeArticle]
        for role in ("stockkeeper", "cook", "nutrition_advisor", "admin"):
            request.user = make_user(role, [role])
            self.assertEqual(model_admin.has_import_permission(request), role != "stockkeeper")

    def test_recipe_badges(self):
        self.client.force_login(make_user("cook", ["cook"]))
        url = reverse("kitchen:showRecipeArticles", args=[self.recipe.pk])
        self.assertContains(self.client.get(url), ">60 %</span>")
        Article.objects.update(edible_percent=0)
        self.assertContains(self.client.get(url), ">0 %</span>")
        Article.objects.update(edible_percent=100)
        self.assertNotContains(self.client.get(url), ">100 %</span>")
        for share in (0, 62, 100):
            RecipeArticle.objects.update(edible_percent_override=share)
            self.assertContains(self.client.get(url), f">Výjimka {share} %</span>")
        with translation.override("en"):
            self.assertContains(self.client.get("/en" + url), ">Override 100 %</span>")
