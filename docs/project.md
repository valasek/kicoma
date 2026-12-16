# KiCoMa architecture and current rules

## How a request moves through the application

- Django routes in config/urls.py connect common pages, kitchen workflows, user profiles, allauth and admin. See kicoma/common, kicoma/users and kicoma/kitchen. Shared templates live in kicoma/templates. Kitchen templates live alongside the app. Browser interactions also depend on kicoma/static/js/project.js.
- In kicoma/kitchen, trace urls.py to views.py, permissions.py, forms.py and tables.py. Most domain calculations are in [models.py](../kicoma/kitchen/models.py). Unit conversion previews, application and undo live in [unit_change.py](../kicoma/kitchen/unit_change.py).
- RecipeArticle links Article to Recipe. MenuRecipe and DailyMenuRecipe link recipes to menus. StockReceiptArticle and StockIssueArticle record document lines separately from recipes.
- Settings in config/settings/base.py configure SQLite with atomic requests. Each customer runs a separate instance with its own storage. Demo middleware selects a language database. See [instance operations](../README.md#instances-and-tenants), config/deploy*.yml and kicoma/middleware.py.
- Docker starts entrypoint.sh, which runs migrations before Gunicorn. Review data compatibility before deploying. The demo reset command replaces demo data. Never use it as test setup on a shared instance.

## Current behavior verified in source

These describe the implementation. Confirm intended changes with the product owner.

| Area | Behavior | Where to check |
| --- | --- | --- |
| Nutrition | Values are per 100 g or 100 ml. A piece with a positive edible percentage needs its own weight. Missing piece weight marks a line incomplete. A blank nutrient contributes zero without setting this flag. | RecipeArticle.nutrition_factor, nutrition_incomplete and nutrition_total |
| Portions | Recipe totals are divided by norm_amount. Zero portions yield zero values. Daily menu recipe rows use the linked recipe's current values. | divide_nutrition, Recipe and DailyMenuRecipe in models.py |
| Stock | Receipt and issue updates convert quantities to stock units and round line quantities to two decimals and VAT-inclusive price deltas to whole units. Repeated article rows are grouped before balance and history updates. | update_article_on_stock and _apply_article_stock_changes |
| Unit changes | A preview can flag rounding differences on approved documents. Stale previews are rejected. Undo can be blocked after later edits. | [unit change tests](../kicoma/kitchen/test_unit_change.py) |
| Access | Cook, stockkeeper, nutrition advisor and admin are distinct roles. For unit changes, cook can change recipe lines, stockkeeper can change articles and nutrition advisor can change both. | permissions.py and UnitChangeViewTests.test_roles |
| Demo | Czech and English have separate databases and sessions. Demo restrictions include signup and password changes. | [demo tests](../kicoma/kitchen/test_demo.py) and README |

## Edible share

[Approved rules](features/edible-share/intent.md) and [tests](../kicoma/kitchen/test_edible_share.py) cover whole percentages from 0 to 100. RecipeArticle inherits Article.edible_percent (default 100) when edible_percent_override is NULL. Zero bypasses piece-weight checks in the calculation. Changes propagate to previously saved menus through live recipe calculations. Quantities, costs and allergens remain unchanged. Preserve both fields in full backups and keep them out of stock spreadsheets.
