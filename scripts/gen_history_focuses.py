#!/usr/bin/env python3
"""Writes the focus branches that nations get for what they did in EU4 and Victoria 2.

Output: data/configurables/historyFocuses.txt (rules and focuses), and in data/blank_mod the ideas, the opinion modifier
and the texts. Change this file, not those.

gen_history_focuses.py [HOI4_DIR [GFM_DIR]]   with the folders, icons, modifiers and flags are checked
"""
import re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLANK = ROOT / "data/blank_mod"
LANGS = ("braz_por", "english", "french", "german", "japanese", "polish", "russian", "simp_chinese", "spanish")


# ---- rewards
def pp(n): return f"add_political_power = {n}"
def stab(x): return f"add_stability = {x}"
def ws(x): return f"add_war_support = {x}"
def men(n): return f"add_manpower = {n}"
def xp(n): return f"army_experience = {n}"
def nxp(n): return f"navy_experience = {n}"
def axp(n): return f"air_experience = {n}"
def guns(n): return f"add_equipment_to_stockpile = {{ type = infantry_equipment amount = {n} producer = ROOT }}"
def tech(cat, bonus=1.0, uses=1): return f"add_tech_bonus = {{ name = history_tech_bonus bonus = {bonus} uses = {uses} category = {cat} }}"
def rally(x=0.05): return f"add_popularity = {{ ideology = ROOT popularity = {x} }}"
def slot(): return "add_research_slot = 1"
def build(kind, n=1, coastal=False):
    where = "is_coastal = yes " if coastal else ""
    return (f"random_owned_controlled_state = {{ limit = {{ is_core_of = ROOT {where}free_building_slots = {{ building = {kind} size > 0 include_locked = yes }} }} "
            f"add_extra_state_shared_building_slots = {n} add_building_construction = {{ type = {kind} level = {n} instant_build = yes }} }}")
def civ(n=1): return build("industrial_complex", n)
def mil(n=1): return build("arms_factory", n)
def dock(n=1): return build("dockyard", n, True)
def roads(n=2):
    one = "random_owned_controlled_state = { limit = { free_building_slots = { building = infrastructure size > 0 } } add_building_construction = { type = infrastructure level = 1 instant_build = yes } }"
    return " ".join([one] * n)
def ore(kind, n): return f"capital_scope = {{ add_resource = {{ type = {kind} amount = {n} }} }}"
def friends(): return "every_other_country = { limit = { has_government = ROOT NOT = { has_war_with = ROOT } } add_opinion_modifier = { target = ROOT modifier = history_kindred } }"
def neighbours(): return "every_neighbor_country = { limit = { NOT = { has_war_with = ROOT } } add_opinion_modifier = { target = ROOT modifier = history_kindred } }"
def claim(): return ("random_other_country = { limit = { is_neighbor_of = ROOT NOT = { is_subject_of = ROOT } NOT = { is_in_faction_with = ROOT } NOT = { has_war_with = ROOT } } "
                     "ROOT = { create_wargoal = { type = annex_everything target = PREV expire = 0 } } }")
def idea(name): return f"add_ideas = history_{name}"


# ---- the branches: name, priority, what a nation needs for it, its idea, its focuses
B = []


def branch(name, prio, need, idea_def, *focuses, needs=1, but=()):
    """focuses: (title, icon, reward, text). 4: root, two, end. 5: the left one goes on. 6: both go on.
    A title that starts with "|" makes the second and third focus a choice."""
    assert 4 <= len(focuses) <= 6, name
    B.append(dict(name=name, prio=prio, need=need.split(), idea=idea_def, focuses=focuses, needs=needs, but=but))


# -- Divided Colonies
branch("congress", 100, "eu4h_congress government:american_republic government:american_republic_campaign",
    ("The Two Houses", "generic_agrarian_reform", "stability_factor = 0.05 political_power_factor = 0.05"),
    ("The Hall Where It Began", "GFX_goal_generic_national_unity", pp(100), "The desks of the first Congress are still in the old hall. We will open it again, and remind the nation that it was talked into being before it was fought for."),
    ("|A Stronger Senate", "GFX_focus_generic_commission", stab(0.05) + " " + pp(50), "Two seats for every state, large or small. The Senate was made to slow things down, and in days like these that is worth a great deal."),
    ("|The People's House", "GFX_focus_generic_election", rally() + " " + ws(0.05), "The House answers to the people, by their number. Let it lead."),
    ("The States Assemble", "GFX_focus_generic_improve_the_administration", idea("congress"), "Delegates of every state take their seats together for the first time in a generation, and mean to get something done."),
    ("A New Federal Compact", "GFX_focus_generic_treaty", civ(2) + " " + stab(0.05), "The old compact joined farms and harbours. The new one joins power lines, highways and factories."))
branch("continental_army", 95, "eu4h_continental_army",
    ("Heirs of the Continental Army", "generic_army_war_college", "army_core_defence_factor = 0.08 training_time_army_factor = -0.05"),
    ("The Army That Made Us", "GFX_focus_generic_soldier_salute", xp(15), "Before there was a government there was an army, unpaid and barefoot, and it held. Every recruit will learn its name."),
    ("The Winter Camp", "GFX_focus_generic_winter_warfare", xp(15) + " " + men(5000), "Our forefathers were drilled in the snow by foreigners who swore at them. We shall do it again, with better boots."),
    ("The Minutemen", "GFX_goal_generic_small_arms", guns(2000), "A rifle by every door, and a list at every town hall."),
    ("The Commander's Oath", "GFX_focus_generic_national_security", idea("continental_army"), "He could have kept his command and did not. Our officers swear his oath to this day."),
    ("The New Continental Line", "GFX_goal_generic_construct_mil_factory", mil(2) + " " + tech("infantry_weapons"), "The old regiments get back their numbers, their colours, and modern arms."))
branch("strongman", 90, "eu4h_strongman",
    ("The Man on Horseback", "generic_oppression", "political_power_factor = 0.1 stability_factor = -0.03 army_org_factor = 0.03"),
    ("The General's Chair", "GFX_focus_generic_military_dictatorship", pp(120), "Once a general took his army into the hall and closed the session. His chair is still there, and it is not empty for long."),
    ("Reward the Officers", "GFX_focus_generic_military_academy", xp(20), "Those who keep the government in place expect to be thanked."),
    ("Order in the Streets", "GFX_focus_generic_home_defense", stab(0.05), "A quiet capital is a loyal capital."),
    ("Rule by Decree", "GFX_goal_generic_political_pressure", idea("strongman"), "Parliaments debate. We decide."),
    ("The Nation in Uniform", "GFX_goal_generic_construct_mil_factory", mil(2) + " " + ws(0.05), "The parade ground is the best school of citizenship, and the arsenal the best employer."))
branch("revolution", 88, "eu4h_revolution eu4h_national_convention",
    ("Children of the Revolution", "generic_volunteer_expedition_bonus", "war_support_factor = 0.05 conscription_factor = 0.05"),
    ("The Bell Still Rings", "GFX_focus_generic_public_meetings", ws(0.05), "It was rung the day we told a king across the sea that we were done with him."),
    ("Read the Declaration", "GFX_focus_generic_printing_press", rally() + " " + pp(50), "In every school, on every square, aloud."),
    ("The Committees of Safety", "GFX_focus_generic_secret_service_agency", stab(0.03) + " " + tech("electronics"), "Once they opened the governor's letters. There are still letters worth opening."),
    ("Liberty's Volunteers", "GFX_focus_generic_army_attack", idea("revolution"), "They came with their own muskets and went home with a country."),
    ("A Friend to Every Republic", "GFX_goal_generic_alliance", friends() + " " + pp(50), "We remember who sent us powder when we had none."))
branch("exiled_court", 88, "eu4h_exiled_court eu4h_american_crown",
    ("The Court Overseas", "generic_king_handled", "stability_factor = 0.05 justify_war_goal_time = -0.1"),
    ("The Throne That Crossed the Sea", "GFX_focus_generic_monarchy_1", stab(0.05), "The crown came here in a ship's hold, wrapped in sailcloth, and it never went back."),
    ("The Old Families", "GFX_focus_generic_court", pp(100), "They followed their king into the wilderness. Their grandsons run the ministries."),
    ("The Colonial Regiments", "GFX_goal_generic_cavalry", men(8000) + " " + xp(10), "Raised to win back the old country, kept to hold the new one."),
    ("Palaces and Opera Houses", "GFX_focus_generic_monarchy_2", idea("exiled_court"), "A court without a season is only an office."),
    ("The Lost Homeland", "GFX_goal_generic_major_war", ws(0.1) + " " + dock(1), "Every coronation oath still names the lands we left. One day it may be more than words."))
branch("dixie", 99, "tag:CSA eu4h_dixie eu4_country_DIX",
    ("The Southern Cause", "generic_agrarian_society", "army_core_defence_factor = 0.1 conscription_factor = 0.1"),
    ("The South Endures", "GFX_focus_generic_national_security", ws(0.05), "They said we would not last the winter. That was a long time ago."),
    ("Beyond Cotton", "GFX_goal_generic_construct_civ_factory", civ(2), "A nation that sells one crop belongs to whoever buys it. Mills, steel and oil will make us our own masters."),
    ("The Gulf Harbours", "GFX_goal_generic_construct_naval_dockyard", dock(2), "Blockade nearly strangled us once. Never again."),
    ("Bury the Old Order", "GFX_focus_generic_land_redistribution", stab(0.05) + " " + men(15000), "The plantation built the South and has held it down ever since. It is time every man who works this land has a share in it."),
    ("The Dixie Line", "GFX_goal_generic_fortify_city", idea("dixie") + " " + mil(1), "Every ridge and river of the border has been fought over before. We know them all by name."))
branch("free_states", 99, "tag:FSA eu4h_free_states eu4_country_FST",
    ("Free Soil, Free Labour", "generic_production_bonus", "production_speed_buildings_factor = 0.08 stability_factor = 0.03"),
    ("Free Soil", "GFX_focus_generic_freedom_council", stab(0.05), "We left the Union rather than share it with slavery. We have not regretted it."),
    ("The Northern Mills", "GFX_goal_generic_construct_civ_factory", civ(2), "Water built them, coal grew them, and electricity will make them the best on the continent."),
    ("The Workers' Hall", "GFX_focus_generic_workers", rally() + " " + pp(50), "Free labour is only free if it can speak up."),
    ("The Lake Arsenals", "GFX_goal_generic_construct_mil_factory", mil(2), "Far from the border and close to the ore."),
    ("The Conscience of a Continent", "GFX_focus_generic_world_peace", idea("free_states") + " " + friends(), "What we stood for then we stand for still, and others may stand with us."))
branch("house_divided", 92, "eu4h_house_divided emancipation+sherman_marched_to_the_sea",
    ("One Nation, Mended", "generic_infantry_bonus", "stability_factor = 0.06 army_core_attack_factor = 0.04"),
    ("The House Divided", "GFX_focus_generic_surrender", pp(75), "Brothers shot at each other across a creek. The last who remember it are very old now."),
    ("The Veterans' Reunion", "GFX_focus_generic_happy_cheer", stab(0.05), "Old men in two colours shake hands over a stone wall, and the whole country weeps."),
    ("Lessons of the Civil War", "GFX_focus_generic_advanced_military_studies", xp(20), "Railways, trenches, telegraphs: our officers saw it all first, at a terrible price."),
    ("Never Again", "GFX_goal_generic_national_unity", idea("house_divided") + " " + rally(), "Whatever divides us now, we have been through worse, and we are still one nation."))
branch("abolition", 80, "eu4h_abolition emancipation ENG_abolish_slavery slavery_ended_event the_final_abolishment_of_serfdom",
    ("The Promise of Freedom", "generic_foreign_capital", "conscription_factor = 0.05 monthly_population = 0.05"),
    ("The Broken Chain", "GFX_focus_generic_freedom_council", stab(0.03) + " " + pp(50), "The law that ended bondage is one page long. Keeping its promise has taken far longer."),
    ("Schools for the Freedmen", "GFX_focus_generic_education", tech("industry"), "It was once a crime to teach them to read. Their grandchildren will teach the rest of us."),
    ("Regiments of the Free", "GFX_focus_generic_diverse_army", men(15000) + " " + xp(10), "They fought for a nation that had not yet decided to have them. Now they will do so as equals."),
    ("Forty Acres", "GFX_focus_generic_land_redistribution", idea("abolition") + " " + civ(1), "The land was promised. We mean to deliver it."))
branch("unfree", 78, "eu4h_slavery_question+slavery_still_stands slavery_still_stands serfdom_not_abolished election_slavery",
    ("An Uneasy Quiet", "generic_political_support", "stability_factor = 0.03 conscription_factor = -0.03 production_speed_buildings_factor = 0.05"),
    ("The Unanswered Question", "GFX_goal_generic_political_pressure", pp(75), "The rest of the world settled this long ago. We have put it off for a century, and it has not gone away."),
    ("|Freedom at Last", "GFX_focus_generic_freedom_council", stab(0.05) + " " + men(20000), "It will cost us the great landowners. It will win us a people."),
    ("|Look Away", "GFX_focus_generic_turning_a_blind_eye", pp(75) + " " + idea("unfree"), "Order first. Someone else may answer the question."),
    ("After the Question", "GFX_focus_generic_modernizing_agriculture", civ(2), "Whichever way it went, the fields must be worked by machines from now on."),
    but=("eu4h_abolition", "emancipation", "the_final_abolishment_of_serfdom"))
branch("great_houses", 90, "eu4h_great_houses",
    ("The Great Houses", "generic_agrarian_society", "political_power_factor = 0.05 consumer_goods_factor = -0.03"),
    ("The Great Houses", "GFX_focus_generic_court", pp(100), "Half a dozen families have owned the good land since the first ships. Nothing is decided without them."),
    ("|A Seat at Their Table", "GFX_focus_generic_industrialists", civ(2), "Their money has to be somewhere. Better in our factories than abroad."),
    ("|Break Up the Estates", "GFX_focus_generic_land_redistribution", stab(0.05) + " " + men(10000), "They were given the land by a king. The nation can take it back."),
    ("The Planters' League", "GFX_focus_generic_farmland", idea("great_houses"), "What began as a club of angry planters now runs grain, credit and half the newspapers."))
branch("vinland", 90, "eu4h_storting eu4h_vinland",
    ("People of Three Shores", "generic_navy_bonus", "navy_max_range_factor = 0.08 stability_factor = 0.04"),
    ("The Landing of Leif", "GFX_focus_generic_atlantic_coast", ws(0.05), "He came before all of them. Every child here knows the ship."),
    ("The Storting Sits", "GFX_focus_generic_scandinavia_flags", rally() + " " + pp(50), "Free farmers, one hall, plain words. It has worked since the first sitting."),
    ("The Fishing Fleet", "GFX_focus_generic_merchant_fleet", dock(2), "A trawler and a minesweeper are not so different, and our crews know every fog bank."),
    ("Children of Three Peoples", "GFX_focus_generic_population_growth", idea("vinland"), "Settler, trapper and native: after three centuries it is hard to say who is what, and few still ask."),
    ("A Union Across the Sea", "GFX_focus_generic_pan_scandinavism", neighbours() + " " + nxp(20), "The old countries are only a week away by steamer. Let us write more often."))
branch("lusitania", 98, "eu4h_lusitania eu4_country_LUS",
    ("The Mustang Republic", "generic_morale_bonus", "cavalry_attack_factor = 0.1 army_speed_factor = 0.05"),
    ("Between Two Giants", "GFX_focus_generic_defensive_reorganization", ws(0.05), "One neighbour wants our coast and the other our plains. We speak a language neither understands, and like it so."),
    ("The Rancher General", "GFX_goal_generic_cavalry", xp(20), "He won with herdsmen against regulars. His campaigns are still the first lesson at the academy."),
    ("Black Gold at the Coast", "GFX_goal_generic_oil_refinery", ore("oil", 12), "They were drilling for water."),
    ("The Mustang Fair", "GFX_focus_generic_horse_studs", idea("lusitania"), "Half the nation comes, and the other half sells them things."),
    ("From Horses to Engines", "GFX_goal_generic_army_motorized", tech("motorized_equipment") + " " + mil(1), "The cavalry gives up its horses last of all, and drives like it rode."))
branch("continent", 85, "eu4h_continent hasmanifestdestiny Maritime_Destiny",
    ("A Continent's Nation", "generic_manpower_bonus", "army_attack_factor = 0.04 justify_war_goal_time = -0.1"),
    ("The Promised Continent", "GFX_goal_generic_demand_territory", pp(75), "The first maps left the west blank, and our forefathers took that as an invitation."),
    ("The Settlers' Roads", "GFX_focus_generic_improve_roads", roads(3), "Wagon ruts became railways. Railways will become highways."),
    ("The Border Forts", "GFX_focus_generic_national_security", xp(15), "Most are museums by now. The best placed will be manned again."),
    ("Fill the Map", "GFX_focus_generic_immigration", idea("continent") + " " + men(10000), "There is room yet, and work, and a train every morning."),
    ("From Sea to Sea", "GFX_goal_generic_more_territorial_claims", claim(), "A line on a map stopped us once. Lines can be moved."))
branch("mines", 62, "eu4h_mines",
    ("Mining Heritage", "generic_production_bonus", "local_resources_factor = 0.08"),
    ("The Old Shafts", "GFX_focus_generic_mining_industry", ore("steel", 8), "Silver paid for the first towns. There was always more down there than silver."),
    ("New Seams", "GFX_focus_generic_mineral_prospecting", ore("tungsten", 6), "Geologists with instruments go where men with mules once guessed."),
    ("The Miners' Towns", "GFX_focus_generic_low_cost_housing", stab(0.03) + " " + men(5000), "They have earned a proper street, a school and a doctor."),
    ("From Ore to Steel", "GFX_focus_generic_steel_mill", idea("mines") + " " + civ(1), "For three centuries we shipped it away raw. No longer."))
branch("plantations", 60, "eu4h_plantations",
    ("Fields for the World", "generic_agrarian_society", "trade_opinion_factor = 0.1 consumer_goods_factor = -0.02"),
    ("What the Fields Built", "GFX_focus_generic_farmland", pp(50), "Sugar, cotton and tobacco paid for the fine squares of the capital, though not for the people who grew them."),
    ("Rubber and Fibre", "GFX_focus_generic_rubber_plantations", ore("rubber", 8), "New crops for a new century."),
    ("The Export Boards", "GFX_goal_generic_positive_trade_relations", neighbours(), "We shall sell together or be bought one by one."),
    ("Mills Beside the Fields", "GFX_goal_generic_construct_civ_factory", idea("plantations") + " " + civ(1), "Why should others spin what we have grown?"))
branch("furs", 60, "eu4h_furs",
    ("Woodsmen", "generic_mountain_warfare", "winter_attrition_factor = -0.15 army_core_defence_factor = 0.04"),
    ("The Fur Roads", "GFX_focus_generic_hill_training", pp(50), "Rivers, portages and trading posts: the first map of this country was drawn by trappers."),
    ("Forest Rangers", "GFX_goal_generic_special_forces", xp(15), "Who can find a marten in the snow can find a machine-gun nest."),
    ("Timber and Paper", "GFX_goal_generic_construct_civ_factory", civ(1), "The beaver is gone. The forest is still here."),
    ("Masters of the Backwoods", "GFX_focus_generic_winter_warfare", idea("furs"), "Winter is not an obstacle to us. It is an ally."))
branch("farms", 58, "eu4h_farms eu4h_herds homestead_act",
    ("A Nation of Farmers", "generic_agrarian_reform", "monthly_population = 0.08 conscription_factor = 0.03"),
    ("The Homesteads", "GFX_focus_generic_farmland", stab(0.03), "A quarter section, a sod house, and nobody's leave to ask."),
    ("Tractors for the Plains", "GFX_focus_generic_modernize_agriculture_2", tech("motorized_equipment"), "A firm that builds a good tractor can build other things."),
    ("Granary of the World", "GFX_focus_generic_agricultural_subsidies", men(10000) + " " + pp(50), "Hungry nations make desperate choices. We can afford to be generous, and remembered for it."),
    ("The Farmers' Sons", "GFX_focus_generic_manpower", idea("farms"), "Strong, patient, good with engines, and used to getting up at four."))
branch("harbours", 58, "eu4h_harbours eu4h_navy",
    ("Sons of the Harbour", "generic_navy_bonus", "industrial_capacity_dockyard = 0.08 navy_max_range_factor = 0.05"),
    ("The Old Harbour Towns", "GFX_focus_generic_atlantic_coast", nxp(15), "Whalers, privateers and smugglers. We come from respectable people."),
    ("The Slipways", "GFX_goal_generic_construct_naval_dockyard", dock(2), "Oak then, steel now, and often the same family firm."),
    ("The Merchant Marine", "GFX_focus_generic_merchant_fleet", "add_equipment_to_stockpile = { type = convoy amount = 30 producer = ROOT }", "A flag on every ocean, and cargo under every flag."),
    ("Command of Our Seas", "GFX_goal_generic_build_navy", idea("harbours") + " " + tech("naval_equipment"), "No fleet shall enter our waters without our leave."))
branch("peoples", 55, "eu4h_peoples eu4h_own",
    ("A Nation of Its Own", "generic_research_bonus", "stability_factor = 0.05 foreign_subversive_activites = -0.15"),
    ("Neither Colony Nor Copy", "GFX_goal_generic_national_unity", stab(0.03) + " " + pp(50), "We have our own songs, our own cooking, and our own way of being rude to visitors."),
    ("The National School", "GFX_focus_generic_education", tech("electronics"), "Our own history, in our own words, from the first page."),
    ("Letters from the Old Country", "GFX_focus_generic_diplomatic_treaty", friends(), "We broke with them long ago. That is no reason not to write."),
    ("One People", "GFX_focus_generic_blue_flags", idea("peoples") + " " + rally(), "Ask anyone here what they are. They will not name a country across the sea."))
branch("awakening", 66, "eu4h_awakening eu4h_quaker",
    ("The Awakened Faith", "generic_pp_unity_bonus", "stability_factor = 0.05 war_support_factor = 0.03"),
    ("The Tent Meetings", "GFX_focus_generic_public_meetings", stab(0.03), "Ten thousand people in a field, one preacher on a cart, and not a dry eye."),
    ("The Circuit Riders", "GFX_focus_generic_radio_communication", rally(), "The preachers went from farm to farm on horseback. Today they do it by wireless, and reach them all at once."),
    ("Colleges of the Faithful", "GFX_focus_generic_university_1", tech("industry"), "Founded to train ministers. They turned out engineers as well."),
    ("A Moral Nation", "GFX_focus_generic_welfare", idea("awakening"), "Soup kitchens, sobriety and a clear conscience."))

# -- EU4's old world
branch("company", 64, "eu4h_company",
    ("Heirs of the Company", "generic_foreign_capital", "trade_opinion_factor = 0.15 production_speed_buildings_factor = 0.03"),
    ("The Company's Ledgers", "GFX_goal_generic_trade", pp(75), "It had its own army, its own coin and its own wars. Its books balance to this day."),
    ("The Trading Houses", "GFX_goal_generic_positive_trade_relations", civ(1), "Pepper is no longer worth a war. Tin, rubber and oil are."),
    ("The Eastern Stations", "GFX_focus_generic_singapore", dock(1) + " " + nxp(10), "A coaling station here, a consulate there: the web still holds."),
    ("Empire by Contract", "GFX_focus_generic_concessions", idea("company"), "Cheaper than conquest, and the shareholders prefer it."))
branch("enlightened", 56, "eu4h_enlightenment eu4h_versailles",
    ("The Academies", "generic_research_bonus", "research_speed_factor = 0.03"),
    ("The Age of Reason", "GFX_focus_generic_printing_press", pp(50), "Our philosophers argued in coffee houses, and the world was never the same."),
    ("The Royal Academies", "GFX_focus_generic_university_2", tech("electronics"), "Founded for astronomers and clockmakers, they are full of people with slide rules now."),
    ("The Great Encyclopedia", "GFX_focus_generic_education", tech("industry"), "All knowledge, in order, for whoever wishes to read."),
    ("Dare to Know", "GFX_focus_generic_university_3", idea("enlightened"), "The motto is still cut above the door."))
branch("reformed_army", 57, "eu4h_reformed_army von_moltke",
    ("The Old Drill", "generic_army_war_college", "army_org_factor = 0.05 planning_speed = 0.1"),
    ("The Drillmasters", "GFX_focus_generic_military_academy", xp(15), "Three shots a minute, in the rain. Such habits outlast the musket."),
    ("The General Staff", "GFX_focus_generic_advanced_military_studies", idea("reformed_army"), "Wars are won at the desk, a year before, by people who like timetables."),
    ("The Regimental Tradition", "GFX_goal_generic_allies_build_infantry", men(8000), "Three centuries of colours hang in the garrison church."),
    ("War by Timetable", "GFX_focus_generic_combined_arms", mil(1) + " " + tech("artillery"), "The railways had their hour. Now it is the turn of engines and radios."))
branch("steam", 54, "eu4h_steam",
    ("First to the Steam Engine", "generic_production_bonus", "industrial_capacity_factory = 0.04 production_factory_max_efficiency_factor = 0.03"),
    ("Where the Engines Were Born", "GFX_goal_generic_production", pp(50), "The first one pumped water from a mine and frightened the horses."),
    ("The Workshop Towns", "GFX_goal_generic_construct_civ_factory", civ(1), "Sooty, loud, and proud of it."),
    ("The Engineers' Institute", "GFX_focus_generic_industrial_experts", tech("industry"), "What a clever mechanic once found by luck, we now find on purpose."),
    ("Workshop of the World", "GFX_focus_generic_mass_production", idea("steam"), "We did it first. We can do it best."))
branch("holy_empire", 72, "emperor_hre",
    ("The Imperial Legacy", "generic_king_handled", "political_power_factor = 0.05 opinion_gain_monthly_factor = 0.2"),
    ("The Eagle with Two Heads", "GFX_focus_generic_court", pp(100), "A thousand years of emperors, and at the end the title was ours."),
    ("The Imperial Diet", "GFX_focus_generic_conference", neighbours(), "Three hundred princes in one room. After that, any conference is easy."),
    ("The Imperial Circles", "GFX_goal_generic_defence", ws(0.05) + " " + xp(10), "Each circle raised its own regiments for the common defence. The idea was sound."),
    ("The Empire Renewed", "GFX_goal_generic_demand_territory", idea("holy_empire") + " " + claim(), "An empire that lived so long cannot be wholly dead."))
branch("heaven", 72, "celestial_emperor century_of_humiliation the_new_army_established beiyang_fleet_established",
    ("Mandate Restored", "generic_central_management", "stability_factor = 0.05 conscription_factor = 0.03"),
    ("The Mandate of Heaven", "GFX_focus_generic_china1", stab(0.03) + " " + pp(50), "Heaven gives the mandate, and flood, famine and foreigners show when it is withdrawn."),
    ("Self-Strengthening", "GFX_goal_generic_construct_mil_factory", mil(1) + " " + guns(1000), "Learn the barbarians' skills in order to hold off the barbarians. It was good advice, taken too slowly."),
    ("The New Army", "GFX_focus_generic_army_doctrines_2", xp(20), "Trained in the modern way, and loyal, we trust, in the old one."),
    ("End the Unequal Treaties", "GFX_goal_generic_forceful_treaty", ws(0.1), "They were signed with gunboats in the river. The gunboats have gone home."),
    ("All Under Heaven", "GFX_goal_generic_more_territorial_claims", idea("heaven") + " " + civ(1), "The centre holds once more."))

# -- Victoria 2
branch("scramble", 70, " ".join(f"{x}_master" for x in ("kenya", "nigeria", "congo", "ghana", "sudan", "senegal", "madagascar", "cameroon", "gabon", "uganda", "niger", "mali", "togo", "guinea", "dahomey", "gambia", "ivc", "chad", "burkina", "sierra_leone", "djibouti", "rwanda")) + " attending_berlin_congress",
    ("The Colonial Service", "generic_foreign_capital", "resistance_growth = -0.05 compliance_growth = 0.05"),
    ("The Berlin Lines", "GFX_goal_generic_occupy_states_coastal", pp(75), "Gentlemen with rulers drew them on a map nobody in the room had walked. We were in the room."),
    ("The Colonial Railway", "GFX_focus_generic_africa_infrastructure", roads(3), "It was meant to run from one ocean to the other. It still might."),
    ("|Askari Regiments", "GFX_focus_generic_africa_defense", men(15000) + " " + xp(10), "They fought our wars for a private's pay. They will do so again, and expect more for it."),
    ("|A Promise of Self-Rule", "GFX_focus_generic_africa_liberation", stab(0.05) + " " + friends(), "It has to come one day. Let it come from us."),
    ("The Colonial Office", "GFX_focus_generic_improve_the_administration_2", idea("scramble") + " " + ore("rubber", 6), "Fewer adventurers, more accountants."), needs=2)
branch("explorers", 45, "YesGoToNorthPole YesGoToSouthPole YesGoToNorthPoleAgain YesGoToSouthPoleAgain YesGoToNorthPoleThird YesGoToSouthPoleThird YesGoToNile beaglevoyaged",
    ("The Explorers' Club", "generic_mountain_warfare", "winter_attrition_factor = -0.1 research_speed_factor = 0.01"),
    ("Flags at the End of the World", "GFX_focus_generic_winter_warfare", ws(0.03) + " " + pp(50), "Some of them came back."),
    ("Polar Aviation", "GFX_focus_generic_long_range_aircraft", axp(15) + " " + tech("air_equipment"), "The dogs did their part. Now we can fly over it."),
    ("The Geographical Society", "GFX_goal_generic_scientific_exchange", tech("electronics"), "Maps, samples and a great many lantern slides."),
    ("No Blank Spaces Left", "GFX_focus_generic_advanced_military_studies", idea("explorers"), "Men who have been there can lead others anywhere."), needs=2)
branch("olympics", 42, " ".join(f"Host{i}Olympiad" for i in range(1, 11)) + " " + " ".join(f"{i}OlympiadWinner" for i in range(1, 11)),
    ("Olympic Spirit", "generic_infantry_bonus", "army_org_factor = 0.02 stability_factor = 0.02"),
    ("The Olympic Flame", "GFX_focus_generic_happy_cheer", stab(0.02) + " " + pp(50), "Our athletes have stood on the top step, and the nation has not stopped talking about it."),
    ("Sport in Every School", "GFX_focus_generic_manpower", men(8000), "Healthy citizens first. Medals will follow."),
    ("A Stadium for the Nation", "GFX_goal_generic_construct_civilian", civ(1), "A hundred thousand seats, and a car park our grandchildren will curse."),
    ("Faster, Higher, Stronger", "GFX_focus_generic_public_meetings", idea("olympics") + " " + neighbours(), "For two weeks nobody argues about anything but the referee."))
branch("world_fair", 40, "had_arch_exhibition museum_build world_fair_planner colonialfairplanner regionalfairplanner 1855Expo eiffel_tower_built started_minoan_excavations pyramid_found famous_archaeologist",
    ("City of Wonders", "generic_research_bonus", "research_speed_factor = 0.02 trade_opinion_factor = 0.05"),
    ("The Great Exhibition", "GFX_goal_generic_scientific_exchange", pp(75), "Iron, glass and gaslight: millions came to see what the century could do."),
    ("The National Museum", "GFX_focus_generic_university_1", stab(0.02), "Some of what is in it was even given to us willingly."),
    ("Pavilions of Industry", "GFX_goal_generic_construct_civ_factory", civ(1) + " " + tech("industry"), "Every exhibitor is a salesman, and every visitor a customer."),
    ("The Fair of Tomorrow", "GFX_focus_generic_electrification", idea("world_fair"), "Television, highways and a robot that smokes. The queue goes round the block."), needs=2)
branch("meiji", 84, "han_system_abolished sent_iwakura_mission fukoku_kyohei_enacted enacted_meiji_constitution imperial_japanese_navy establish_the_kaitakushi tondenhei",
    ("Rich Country, Strong Army", "generic_production_bonus", "industrial_capacity_factory = 0.04 industrial_capacity_dockyard = 0.05"),
    ("The Restoration's Work", "GFX_focus_generic_japanese_imperial_glory", pp(75), "In one lifetime, from topknots to turbines."),
    ("The Mission Abroad", "GFX_goal_generic_scientific_exchange", tech("industry") + " " + tech("electronics"), "They went round the world with notebooks and asked very polite questions about everything."),
    ("Rich Country", "GFX_goal_generic_construct_civ_factory", civ(2), "First half of the slogan."),
    ("The Schools of War", "GFX_focus_generic_military_academy", xp(15) + " " + nxp(15), "One foreign teacher for the army, another for the fleet. The two have not spoken since."),
    ("Strong Army", "GFX_goal_generic_construct_mil_factory", idea("meiji") + " " + mil(2), "Second half of the slogan."))
branch("shogunate", 83, "shogunate_westernizes enacted_shogunate_constitution supports_shogun",
    ("The Shogun's Peace", "generic_central_management", "stability_factor = 0.05 army_core_defence_factor = 0.05"),
    ("The Bakufu Endures", "GFX_focus_generic_military_dictatorship", stab(0.03) + " " + pp(50), "They came with black ships to open us. We opened, a little, and stayed what we were."),
    ("The Daimyo's Council", "GFX_focus_generic_court", pp(75), "Lords who once burned each other's castles now share a committee room."),
    ("Dutch Learning", "GFX_focus_generic_university_1", tech("industry"), "We read their books for two centuries before they arrived. We were ready."),
    ("Sword and Rifle", "GFX_goal_generic_small_arms", idea("shogunate") + " " + mil(1), "A sword at the belt, a rifle in the hand, and an engineer behind every company."))
branch("zollverein", 82, "zollverein_proclaimed prussian_germany crown_from_the_gutter",
    ("The Customs Union", "generic_foreign_capital", "production_speed_buildings_factor = 0.05 trade_opinion_factor = 0.1"),
    ("The Customs Union", "GFX_focus_generic_monetary_union", pp(75), "First they agreed on tariffs. The rest followed almost by itself."),
    ("The Railway Net", "GFX_focus_generic_railroad", roads(3), "Every line was laid with one eye on the timetable and the other on the frontier."),
    ("Coal and Iron", "GFX_focus_generic_steel_mill", ore("steel", 10), "Not speeches and majority votes, someone once said."),
    ("A Common Market", "GFX_goal_generic_positive_trade_relations", idea("zollverein") + " " + neighbours() + " " + civ(1), "What worked for thirty-nine states may work for a continent."))
branch("spring", 68, "had_liberal_revolution 2nd_republic national_workshops promised_national_railway vormaerz+wants_to_unify roman_republic_joins",
    ("Spirit of the Barricades", "generic_political_support", "stability_factor = 0.03 war_support_factor = 0.03"),
    ("The Springtime of Peoples", "GFX_focus_generic_blue_flags", rally() + " " + pp(50), "For a few weeks everything seemed possible, and the tricolours were sold out."),
    ("The Constitution's Promise", "GFX_focus_generic_treaty", stab(0.05), "They were promised it on a balcony by a frightened king. It is worth finishing."),
    ("The National Workshops", "GFX_focus_generic_public_works", civ(1), "Work for all who ask. It was a good idea, abandoned in a panic."),
    ("The Peoples' Fraternity", "GFX_focus_generic_world_peace", idea("spring") + " " + friends(), "They sang each other's songs, once."))
branch("suez", 50, "suez_builder suez_egypt_intervention mex_panama panama_compromise treaty_of_paris_1898",
    ("Keepers of the Canal", "generic_navy_bonus", "navy_max_range_factor = 0.1 trade_opinion_factor = 0.05"),
    ("The Isthmus", "GFX_focus_generic_the_suez", pp(75), "A ditch through sand and swamp, and the whole world's trade turned round to use it."),
    ("Stations on the Route", "GFX_focus_generic_coastal_fort", nxp(20), "Who holds the gate must be able to shut it."),
    ("The Canal Company", "GFX_goal_generic_trade", civ(1) + " " + pp(50), "Every ship pays, by the ton."),
    ("Guardians of the Sea Lanes", "GFX_goal_generic_build_navy", idea("suez") + " " + dock(1), "From lock to lock and coast to coast."))
branch("five_years", 74, "five_year_plan",
    ("Plan and Quota", "generic_central_management", "industrial_capacity_factory = 0.06 consumer_goods_factor = 0.02"),
    ("The First Plan", "GFX_focus_generic_central_planning", pp(75), "Everything was counted, and some of the numbers were even true."),
    ("Heroes of Labour", "GFX_focus_generic_workers", stab(0.03), "He cut fourteen times his quota. His colleagues have mixed feelings."),
    ("Cities from Nothing", "GFX_focus_generic_steel_mill", civ(2), "Two winters ago there was only steppe here."),
    ("The Next Plan", "GFX_goal_generic_production2", idea("five_years") + " " + mil(1), "This time with more tanks."))
branch("tanzimat", 76, "tanzimat_reforms_enacted reforms_of_abdulmejid_I reforms_of_abdul_hamid_II muhammad_alis_reforms_enacted enact_ismail_pasha_reforms young_turks had_ataturk_reforms gulhane_edict",
    ("The Reordering", "generic_central_management", "political_power_factor = 0.05 research_speed_factor = 0.02"),
    ("The Edict in the Rose Garden", "GFX_focus_generic_treaty", stab(0.03) + " " + pp(50), "Equal before the law, all of them. It was read aloud among the roses, and half the court turned pale."),
    ("New Schools, New Officers", "GFX_focus_generic_military_academy", xp(15) + " " + tech("industry"), "They learned French, mathematics and impatience."),
    ("The Hejaz Line", "GFX_focus_generic_railroad", roads(3), "Paid for by the faithful, one coin at a time."),
    ("No Longer the Sick Man", "GFX_focus_generic_phoenix", idea("tanzimat") + " " + mil(1), "The doctors have all died. The patient has not."))
branch("self_westernised", 38, "using_foreign_weapons using_foreign_artillery using_foreign_shipyards using_foreign_ships princes_receive_foreign_education enact_rama_v_reforms thesaphiban_reforms",
    ("Borrowed Tools, Own Hands", "generic_foreign_capital", "production_speed_buildings_factor = 0.05 research_speed_factor = 0.01"),
    ("Borrowed Tools", "GFX_goal_generic_dangerous_deal", guns(1000), "The first good rifles came in crates marked as farm tools."),
    ("Princes Abroad", "GFX_focus_generic_university_1", tech("industry"), "They came home with degrees, moustaches and opinions."),
    ("Our Own Arsenal", "GFX_goal_generic_construct_mil_factory", mil(1), "A country that buys its rifles rents its freedom."),
    ("Among the Modern Nations", "GFX_focus_generic_league_of_nations", idea("self_westernised") + " " + pp(50), "They stopped sending gunboats and started sending salesmen. We count that as respect."), needs=3)
branch("springbok", 81, "greater_south_africa united_boer_saf_fired pioneer_column_boer boer_commandos",
    ("Commando Tradition", "generic_morale_bonus", "army_core_defence_factor = 0.08 army_speed_factor = 0.03"),
    ("The Open Veld", "GFX_focus_generic_africa_defense", ws(0.05), "They came by ox-wagon to be left alone, and have been arguing with the neighbours ever since."),
    ("The Commandos Ride", "GFX_goal_generic_cavalry", xp(20), "No uniforms, no parades and no wasted shots."),
    ("Gold on the Ridge", "GFX_focus_generic_expand_gold_mining", civ(2), "A farmer kicked a stone, and a city grew there."),
    ("The Greater Union", "GFX_focus_generic_africa_factory", idea("springbok") + " " + ore("chromium", 8), "From the Cape to the great rivers, one railway gauge and one government."))
branch("pax", 77, "pax_britannica gov_india treaty_of_nanking schomburgked perp_truce_done",
    ("The Imperial Peace", "generic_navy_bonus", "naval_speed_factor = 0.03 compliance_growth = 0.05"),
    ("The Long Peace", "GFX_focus_generic_british_trade", pp(100), "One fleet kept the seas quiet for a century, chiefly by being larger than the next two."),
    ("The Civil Service", "GFX_focus_generic_improve_the_administration", stab(0.05), "A few hundred clerks and a great many forms."),
    ("The Two-Power Standard", "GFX_goal_generic_navy_battleship", dock(2) + " " + tech("naval_equipment"), "As many battleships as the next two put together. The next two keep building."),
    ("Conference of the Dominions", "GFX_focus_generic_conference", idea("pax") + " " + friends(), "They come as children and argue like equals. It is time to say so in writing."), needs=2)
branch("tricolour", 77, "tonkin_campaign french_claimed_the_rhine 3rd_republic french_assimilation enacted_french_schooling madagascar_master+cochinchina_campaign",
    ("The Civilising Mission", "generic_army_war_college", "army_attack_factor = 0.03 resistance_growth = -0.05"),
    ("The Schoolmaster's Republic", "GFX_focus_generic_education", stab(0.03) + " " + pp(50), "The black-coated hussars: one in every village, teaching the same page at the same hour."),
    ("Eyes on the Rhine", "GFX_goal_generic_fortify_city", ws(0.05) + " " + xp(10), "Never speak of it. Always think of it."),
    ("The Colonial Infantry", "GFX_focus_generic_jungle_troops", men(12000), "From the delta to the desert, under one flag."),
    ("A Greater Motherland", "GFX_goal_generic_national_unity", idea("tricolour") + " " + mil(1), "A hundred million, they like to say, counting everyone."), needs=2)


# ---- writing
SPOTS = {4: [(0, 0, ()), (-1, 1, (0,)), (1, 1, (0,)), (0, 2, (1, 2))],
         5: [(0, 0, ()), (-1, 1, (0,)), (1, 1, (0,)), (-1, 2, (1,)), (0, 3, (3, 2))],
         6: [(0, 0, ()), (-1, 1, (0,)), (1, 1, (0,)), (-1, 2, (1,)), (1, 2, (2,)), (0, 3, (3, 4))]}


def fmt(block, tabs):
    """one statement a line"""
    out, depth, line = [], 0, ""
    for w in block.split():
        line += (" " if line else "") + w
        if w == "{": out.append("\t" * (tabs + depth) + line); depth += 1; line = ""
        elif w == "}": depth -= 1; out.append("\t" * (tabs + depth) + "}"); line = ""
        elif re.fullmatch(r"\S+ [=<>] \S+", line): out.append("\t" * (tabs + depth) + line); line = ""
    assert not line and not depth, block
    return "\n".join(out)


def main():
    rules, ideas, loc = [], [], {"history_tech_bonus": "Lessons of the Past", "history_kindred": "Shared History"}
    for b in sorted(B, key=lambda b: -b["prio"]):
        n = b["name"]
        r = [f"history_branch = {{\n\tname = {n}\n\tpriority = {b['prio']}"]
        if b["needs"] > 1: r.append(f"\tneeds = {b['needs']}")
        for x in b["need"]:
            if x.startswith("tag:"): r.append(f"\ttag = {x[4:]}")
            elif x.startswith("government:"): r.append(f"\tgovernment = {x[11:]}")
            else: r.append("\tflag = " + x)
        r += [f"\tnot = {x}" for x in b["but"]]
        fs, choice = b["focuses"], b["focuses"][1][0].startswith("|") and b["focuses"][2][0].startswith("|")
        second = [i for i, f in enumerate(fs) if f[0].startswith("|")]
        ids = [f"history_{n}_{i + 1}" for i in range(len(fs))]
        spots = list(SPOTS[len(fs)])
        if choice:  # after a choice either way must lead on
            spots[3] = (0, 2, None)
            if len(fs) == 5: spots[4] = (0, 3, (3,))
        elif second == [2, 3]:  # root, one, then the choice below it
            spots = [(0, 0, ()), (0, 1, (0,)), (-1, 2, (1,)), (1, 2, (1,)), (0, 3, None)]
        for i, (title, icon, reward, text) in enumerate(fs):
            x, y, before = spots[i]
            f = [f"\tfocus = {{\n\t\tid = {ids[i]}\n\t\ticon = {icon}\n\t\tx = {x}\n\t\ty = {y}"]
            if i: f.append(f"\t\trelative_position_id = {ids[0]}")
            for p in before if before is not None else ():
                f.append(f"\t\tprerequisite = {{ focus = {ids[p]} }}")
            if before is None: f.append(f"\t\tprerequisite = {{ focus = {ids[second[0]]} focus = {ids[second[1]]} }}")
            if i in second: f.append(f"\t\tmutually_exclusive = {{ focus = {ids[sum(second) - i]} }}")
            f.append(f"\t\tcost = {5 if i == 0 else 10}")
            if "create_wargoal" in reward: f.append("\t\tavailable = { is_subject = no }")
            f.append(f"\t\tai_will_do = {{ factor = {2 if 'create_wargoal' in reward else 5} }}")
            f.append("\t\tcompletion_reward = {\n" + fmt(reward, 3) + "\n\t\t}\n\t}")
            r.append("\n".join(f))
            loc[ids[i]], loc[ids[i] + "_desc"] = title.lstrip("|"), text
        rules.append("\n".join(r) + "\n}\n")
        name, picture, mods = b["idea"]
        ideas.append(f"\t\thistory_{n} = {{\n\t\t\tallowed = {{ always = no }}\n\t\t\tallowed_civil_war = {{ always = yes }}\n\t\t\tremoval_cost = -1\n\t\t\tpicture = {picture}\n\t\t\tmodifier = {{\n{fmt(mods, 4)}\n\t\t\t}}\n\t\t}}")
        loc["history_" + n], loc["history_" + n + "_desc"] = name, fs[-1][3]
        assert any(f"add_ideas = history_{n}" in f[2] for f in fs), n
    note = "# Made by scripts/gen_history_focuses.py - change that instead.\n"
    (ROOT / "data/configurables/historyFocuses.txt").write_text(note + "# A nation gets a branch when at least `needs` (1) of its flags, tags and governments fit (a+b: both flags) and no `not` flag is set.\n\n" + "\n".join(rules), encoding="utf-8")
    (BLANK / "common/ideas/_history_ideas.txt").write_text(note + "ideas = {\n\tcountry = {\n" + "\n".join(ideas) + "\n\t}\n}\n", encoding="utf-8")
    (BLANK / "common/opinion_modifiers").mkdir(exist_ok=True)
    (BLANK / "common/opinion_modifiers/history_opinion_modifiers.txt").write_text(note + "opinion_modifiers = {\n\thistory_kindred = {\n\t\tvalue = 20\n\t}\n}\n", encoding="utf-8")
    for l in LANGS:
        (BLANK / f"localisation/{l}/history_focuses_l_{l}.yml").write_text(f"\ufeffl_{l}:\n" + "".join(f' {k}:0 "{v}"\n' for k, v in loc.items()), encoding="utf-8")
    print(len(B), "branches,", sum(len(b["focuses"]) for b in B), "focuses")
    check()


def check():
    read = lambda p: p.read_text("utf-8", "replace")
    if len(sys.argv) > 1:
        g = Path(sys.argv[1])
        gfx = {m for f in [*(g / "interface").glob("*.gfx"), *(BLANK / "interface").glob("*.gfx"), *(g / "dlc").rglob("*.gfx"), *(g / "integrated_dlc").rglob("*.gfx")] for m in re.findall(r'"(GFX_\w+)"', read(f))}
        docs = {k: set(re.findall(r"(?m)^## (\w+)", read(g / f"documentation/{k}_documentation.md"))) for k in ("effects", "modifiers", "triggers")}
        for b in B:
            if "GFX_idea_" + b["idea"][1] not in gfx: print("no picture", b["idea"][1])
            for m in re.findall(r"(\w+) =", b["idea"][2]):
                if m not in docs["modifiers"]: print("no modifier", m)
            for f in b["focuses"]:
                if f[1] not in gfx: print("no icon", f[1])
                for w in re.findall(r"(\w+) = \{", f[2]) + re.findall(r"^(\w+) =", f[2]):
                    if w not in docs["effects"] | docs["triggers"] | {"limit", "NOT", "ROOT", "capital_scope"}: print("unknown", w, "in", f[0])
    if len(sys.argv) > 2:
        g = Path(sys.argv[2])
        have = {x for d in ("decisions", "events", "history/countries") for f in (g / d).rglob("*.txt") for x in re.findall(r"set_country_flag\s*=\s*(\w+)", f.read_text("cp1252", "replace"))}
        for b in B:
            for x in [y for n in b["need"] for y in n.split("+")] + list(b["but"]):
                if not x.startswith(("eu4", "tag:", "government:")) and x not in have and x not in ("emperor_hre", "celestial_emperor"): print("GFM never sets", x)


main()
