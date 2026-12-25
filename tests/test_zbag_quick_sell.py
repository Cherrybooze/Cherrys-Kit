"""zBag quick sell: what it reads from an item's tooltip, and which items it sells."""
import unittest

from zbag_client import Client

SWORD = {"type": "One-handed Sword", "position": "Main Hand", "tier": 4, "dura": 110, "level": 62, "price": 3655,
         "patk": 812, "stats": ["Strength +30"]}
# every line the game can put between a piece of gear's name and its tier, alone
NOTES = {
    "protected": {"protect": True}, "locked": {"lock": True}, "bound": {"bound": True}, "binds": {"binds": True},
    "suit skill": {"suitSkill": True}, "item shop": {"shop": True}, "PK protection": {"pkProtect": True},
    "no PK drop": {"noDrop": True}, "no refining": {"noRefine": True}, "no tier": {"noQuality": True},
    "no transmutor": {"noBox": True}, "no drill": {"noDrill": True}, "unique": {"unique": True},
    "uses": {"uses": "3/5"}, "stack": {"count": 20}, "time left": {"time": "7 Days"},
}
ALL_NOTES = {key: value for note in NOTES.values() for key, value in note.items() if key != "binds" and key != "lock"}


class ItemTests(unittest.TestCase):
    def check(self, client, item, **want):
        client.item(5, "Thing", **item)
        data = client.data(5)
        for key, value in want.items():
            self.assertEqual(data[key], value, key)
        return data

    def test_gear_is_read_whatever_stands_above_its_tier(self):
        want = dict(tier=4, totalDur=110, currentDur=110, level=62, type="One-handed Sword", position="Main Hand",
                    worth=3655, patk=812)
        for language in ("en", "de", "es", "fr"):
            client = Client(language)
            for name, note in {"nothing": {}, "everything": ALL_NOTES, **NOTES}.items():
                with self.subTest(language=language, note=name):
                    self.check(client, {**SWORD, **note}, **want)

    def test_gear_is_read_with_a_line_no_one_knows_above_its_tier(self):
        self.check(Client(), {**SWORD, "newLine": "A line of a later version"},
                   totalDur=110, level=62, type="One-handed Sword", worth=3655)

    def test_lines_between_the_tier_and_the_type(self):
        for language in ("en", "de", "es", "fr"):
            client = Client(language)
            with self.subTest(language=language):
                self.check(client, {**SWORD, "power": 20, "costume": True, "tooLow": True, "class": "Warrior"},
                           totalDur=110, level=62, type="One-handed Sword")
                # a limit without a level, and none at all
                self.check(client, {**SWORD, "level": 1, "class": "Warrior"}, level=None, type="One-handed Sword")
                self.check(client, {**SWORD, "level": 1}, level=None, type="One-handed Sword", totalDur=110)

    def test_other_items(self):
        for language in ("en", "de", "es", "fr"):
            client = Client(language)
            with self.subTest(language=language):
                self.check(client, {"type": "Potion", "level": 40, "price": 120, "count": 99, "uses": "3", **NOTES["unique"]},
                           level=40, type="Potion", worth=120, totalDur=None)
                self.check(client, {"type": "Material", "price": 5, "count": 7}, type="Material", worth=5, level=None)
                # ammunition has a tier but no durability
                self.check(client, {"type": "Arrow", "position": "Ammo", "tier": 2, "level": 30, "price": 1},
                           type="Arrow", tier=2, level=30, worth=1, totalDur=None)
                # planting skill and seed kind stand below the type: no level needed to use the item
                self.check(client, {"type": "Seed", "plant": ["Kind: Herb", client.words["TOOLTIP_LIMIT_TEXT"] + " Planting 30"],
                                    "price": 9}, type="Seed", level=None, worth=9)
                self.check(client, {"type": "Quest Item", "cantSell": True}, type="Quest Item", worth=None, cantSell=True)

    def test_an_item_without_a_type_has_none(self):
        client = Client()
        data = self.check(client, {"price": 10}, type=None, worth=10)
        self.assertTrue(data.marks["Worth: 10 Gold"])
        self.check(client, {"cantSell": True}, type=None, worth=None)

    def test_a_piece_with_only_a_position_is_of_that_kind(self):
        self.check(Client(), {"position": "Ring", "tier": 3, "dura": 100, "power": 20, "level": 50, "price": 77, "pdef": 5},
                   type="Ring", totalDur=100, level=50, worth=77, pdef=5)

    def test_what_the_sort_modes_compare(self):
        for language in ("en", "de", "es", "fr"):
            client = Client(language)
            with self.subTest(language=language):
                self.check(client, {**SWORD, "patk": 812.5, "speed": 1.8, "matk": 1204, "runes": "2/4"},
                           patk=812, speed=1, matk=1204, pdef=None, runesUsed=2, runesTotal=4)
                self.check(client, {"type": "Plate", "position": "Chest", "tier": 4, "dura": 100, "pdef": 15012, "mdef": 7003},
                           pdef=15012, mdef=7003, patk=None, matk=None, runesTotal=None)

    def test_prices_with_each_language_s_thousands_sign(self):
        for language, text in (("en", ","), ("de", "."), ("fr", " ")):
            client = Client(language)
            self.assertEqual(client.g.COMMA, text)
            for price in (1, 999, 1000, 3655, 1234567):
                with self.subTest(language=language, price=price):
                    self.check(client, {"type": "Material", "price": price}, worth=price)

    def test_a_game_that_does_not_give_its_words_is_read_by_the_language_file(self):
        client = Client("en", texts=False)
        self.check(client, {**SWORD, "bound": True, "shop": True, "noDrop": True, "count": 3, "time": "7 Days"},
                   totalDur=110, level=62, type="One-handed Sword", worth=3655, isBound=True, isItemShopItem=True)
        self.check(client, {**SWORD, "protect": True, "unique": True}, totalDur=110, level=62, type="One-handed Sword")

    def test_stats_and_description_come_after_the_price(self):
        client = Client()
        data = self.check(client, {**SWORD, "stats": ["Wisdom +9", "Strength +30"], "note": "An old blade."},
                          flavorText=None)
        self.assertEqual(list(data.attributes.values()), ["Strength +30", "Wisdom +9"])
        self.check(client, {"type": "Potion", "price": 10, "note": "Heals."}, flavorText="Heals.")


class QuickSellTests(unittest.TestCase):
    def test_durability_and_level_limits_hold_whatever_else_the_item_says(self):
        for language in ("en", "de", "es", "fr"):
            for setting, item in (("dontQuickSellDurability", {"dura": 110, "level": 10}),
                                  ("dontQuickSellLevel", {"dura": 80, "level": 62})):
                client = Client(language, settings={setting: 100 if "Dura" in setting else 60})
                for slot, (name, note) in enumerate({"everything": ALL_NOTES, **NOTES}.items(), 1):
                    client.item(slot, name, **{**SWORD, **item, **note, "count": 1})
                client.item(60, "plain", **{**SWORD, "dura": 90, "level": 20})
                with self.subTest(language=language, setting=setting):
                    self.assertEqual(client.quick_sell(), ["plain"])

    def test_the_limit_itself_is_still_sold(self):
        client = Client(settings={"dontQuickSellDurability": 110, "dontQuickSellLevel": "62"})
        client.item(1, "same", **SWORD)
        client.item(2, "more durable", **{**SWORD, "dura": 111})
        client.item(3, "higher", **{**SWORD, "level": 63})
        self.assertEqual(client.quick_sell(), ["same"])

    def test_the_legendary_tick_stands_for_everything_rarer_too(self):
        for ticked in range(6):
            client = Client(settings={"dontQuickSellRarity%d" % ticked: 1})
            for quality in range(10):
                client.item(quality + 1, "q%d" % quality, type="Material", price=5, quality=quality)
            kept = [quality for quality in range(10) if min(quality, 5) == ticked]
            self.assertEqual(client.quick_sell(), ["q%d" % quality for quality in range(10) if quality not in kept])

    def test_never_sell_always_wins(self):
        for ignore in (0, 1):
            client = Client(settings={"quickSellIgnoreOptions": ignore, "dontQuickSellLevel": 10})
            client.item(1, "Heirloom", **SWORD)
            client.item(2, "Heirloom", **SWORD)
            client.item(3, "Rare Ore", type="Material", price=5)
            client.item(4, "Potion", type="Potion", price=5)
            client.always("Heirloom")
            client.never("Heirloom")
            client.never("Material", 3)
            with self.subTest(ignore=ignore):
                self.assertEqual(client.quick_sell(), ["Potion"])

    def test_always_sell_goes_over_the_limits(self):
        client = Client(settings={"dontQuickSellLevel": 10, "dontQuickSellRarity0": 1})
        client.item(1, "Heirloom", **SWORD)
        client.item(2, "Other sword", **SWORD)
        client.item(3, "Ore", type="Material", price=5)
        client.always("Heirloom")
        client.always("Material", 3)
        self.assertEqual(client.quick_sell(), ["Heirloom", "Ore"])

    def test_ignoring_the_options_sells_everything_that_can_be_sold(self):
        client = Client(settings={"quickSellIgnoreOptions": 1, "dontQuickSellLevel": 10, "dontQuickSellRarity5": 1})
        client.item(1, "Heirloom", quality=7, **SWORD)
        client.item(2, "Quest Letter", type="Quest Item", cantSell=True)
        client.item(3, "No price shown", type="Material")
        self.assertEqual(client.quick_sell(), ["Heirloom", "No price shown"])
        self.assertEqual(client.chat, ["Total sale: 3655"])

    def test_an_item_without_a_price_is_not_sold(self):
        client = Client()
        client.item(1, "Quest Letter", type="Quest Item", cantSell=True)
        client.item(2, "No price shown", type="Material")
        client.always("Quest Letter")
        client.always("No price shown")
        self.assertEqual(client.quick_sell(), [])

    def test_a_never_sell_entry_for_a_line_above_the_type(self):
        # the old reading took "Protected" for the type of a protected sword, so such entries are in players' lists
        client = Client()
        client.item(1, "Protected sword", protect=True, **SWORD)
        client.item(2, "Bound sword", bound=True, **SWORD)
        client.item(3, "Sword", **SWORD)
        client.never("Protected", 3)
        client.never("Bound", 3)
        self.assertEqual(client.quick_sell(), ["Sword"])
        client = Client(settings={"dontQuickSellLevel": 10})
        client.item(1, "Protected sword", protect=True, **SWORD)
        client.always("Protected", 3)
        self.assertEqual(client.quick_sell(), [])

    def test_a_never_sell_entry_without_a_kind_means_the_item(self):
        for kind in (1, 4, None):
            client = Client(settings={"dontQuickSellLevel": 10})
            client.item(1, "Ore", type="Material", price=5)
            client.item(2, "Heirloom", **SWORD)
            client.never("Ore", kind)
            client.always("Heirloom", kind)  # this one has never sold anything, and doesn't start to
            self.assertEqual(client.quick_sell(), [], kind)

    def test_another_character_s_entries_do_not_count(self):
        client = Client(settings={"dontQuickSellLevel": 10})
        for slot, name in enumerate(("Mine", "Theirs", "Everyone's"), 1):
            client.item(slot, name, **SWORD)
        client.item(4, "Ore", type="Material", price=5)
        client.always("Mine", char="Aria")
        client.always("Theirs", char="Bob")
        client.always("Everyone's")
        client.never("Ore", char="Bob")
        self.assertEqual(client.quick_sell(), ["Mine", "Everyone's", "Ore"])

    def test_only_the_slots_the_window_shows(self):
        client = Client()
        for slot in (1, 31, 61, 90, 91, 150):  # bags 1 to 3 are ticked
            client.item(slot, "slot %d" % slot, type="Material", price=5)
        self.assertEqual(client.quick_sell(), ["slot 1", "slot 31", "slot 61", "slot 90"])

    def test_a_page_without_rent_is_left_alone(self):
        for ignore in (0, 1):
            client = Client(settings={"quickSellIgnoreOptions": ignore})
            client.g.RENT[3] = -1
            client.item(60, "open", type="Material", price=5)
            client.item(61, "no rent", type="Material", price=5)
            self.assertEqual(client.quick_sell(), ["open"])

    def test_the_range(self):
        for first, last, want in ((1, 180, [1, 40, 80]), (40, 60, [40]), ("40", "80", [40, 80]), (80, 40, [])):
            client = Client(settings={"quicksellstartslotnumber": first, "quicksellendslotnumber": last})
            for slot in (1, 40, 80):
                client.item(slot, "slot %d" % slot, type="Material", price=5)
            self.assertEqual(client.quick_sell(), ["slot %d" % slot for slot in want], (first, last))
        client = Client(settings={"quicksellstartslotnumber": 0})
        client.item(1, "Ore", type="Material", price=5)
        self.assertEqual(client.quick_sell(), [])
        self.assertIn("disabled", client.chat[0])
        client = Client(settings={"quicksellendslotnumber": 181})
        client.item(1, "Ore", type="Material", price=5)
        self.assertEqual(client.quick_sell(), [])
        self.assertIn("Invalid", client.chat[0])

    def test_the_total_counts_whole_stacks(self):
        client = Client()
        client.item(1, "Ore", type="Material", price=1200, count=20)
        client.item(2, "Sword", **SWORD)
        client.quick_sell()
        self.assertEqual(client.chat, ["Total sale: 27655"])

    def test_locked_items_are_left_out(self):
        client = Client()
        client.item(1, "Ore", type="Material", price=1200, count=20)
        client.item(2, "In a trade", type="Material", price=70, locked=True)
        self.assertEqual(client.quick_sell(), ["Ore"])
        self.assertEqual(client.quick_sell(), [])  # the shop hasn't answered yet
        self.assertEqual(client.chat, ["Total sale: 24000", "Total sale: 0"])

    def test_nothing_is_sold_while_zbag_sorts(self):
        client = Client()
        client.item(1, "Ore", type="Material", price=5)
        client.lua.execute("BagSort.timer, BagSort.SortStartTime = 7, now")
        self.assertEqual(client.quick_sell(), [])
        self.assertIn("still sorting", client.chat[0])
        client.g.now = 200  # a sort gives up after 30 seconds
        self.assertEqual(client.quick_sell(), ["Ore"])

    def test_without_a_shop_nothing_is_used(self):
        client = Client()
        client.item(1, "Potion", type="Potion", price=5)
        client.lua.execute("STORE.visible = false")
        self.assertEqual(client.quick_sell(), [])
        self.assertEqual(list(client.g.used.values()), [])

    def test_shift_click_opens_the_settings_and_sells_nothing(self):
        client = Client()
        client.item(1, "Ore", type="Material", price=5)
        client.g.shift = True
        self.assertEqual(client.quick_sell(), [])
        self.assertTrue(client.g.zBagQuickSellConfigFrame.visible)


if __name__ == "__main__":
    unittest.main()
