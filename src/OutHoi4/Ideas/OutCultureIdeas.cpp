#include "src/OutHoi4/Ideas/OutCultureIdeas.h"
#include "external/common_items/Log.h"
#include "external/common_items/OSCompatibilityLayer.h"
#include <fstream>
#include <map>
#include <regex>
#include <sstream>



namespace
{

std::set<std::string> FindCultures(const std::filesystem::path& file, const std::string& pattern)
{
	std::ifstream input(file);
	std::stringstream contents;
	contents << input.rdbuf();
	const std::string text = contents.str();

	std::set<std::string> cultures;
	const std::regex culture_regex(pattern);
	for (auto match = std::sregex_iterator(text.begin(), text.end(), culture_regex); match != std::sregex_iterator();
		  ++match)
	{
		cultures.insert((*match)[1].str());
	}
	return cultures;
}


std::ofstream OpenOutput(const std::filesystem::path& file)
{
	std::filesystem::create_directories(file.parent_path());
	std::ofstream output(file);
	if (!output.is_open())
	{
		throw std::runtime_error("Could not create " + file.string());
	}
	return output;
}

} // namespace



void HoI4::OutputMissingCultureIdeas(const std::filesystem::path& output_folder,
	 const std::set<std::string>& used_cultures,
	 const Vic2::CultureGroups& culture_groups,
	 const Vic2::Localisations& vic2_localisations)
{
	const std::set<std::string> with_idea =
		 FindCultures(output_folder / "common/ideas/_cultures.txt", R"(\n\t\tculture_(\w+)\s*=)");
	const std::set<std::string> with_picture =
		 FindCultures(output_folder / "interface/culture_ideas.gfx", R"(GFX_idea_culture_(\w+))");

	std::ofstream ideas = OpenOutput(output_folder / "common/ideas/_converted_cultures.txt");
	ideas << "ideas = {\n\tcountry = {\n";
	std::ofstream pictures = OpenOutput(output_folder / "interface/converted_culture_ideas.gfx");
	pictures << "spriteTypes = {\n";
	for (const auto& culture: used_cultures)
	{
		if (!with_idea.contains(culture))
		{
			ideas << "\t\tculture_" << culture << " = {\n";
			ideas << "\t\t\tremoval_cost = -1\n";
			ideas << "\t\t\tallowed = { always = no } allowed_civil_war = { always = yes }\n";
			ideas << "\t\t\tpicture = culture_" << culture << "\n";
			ideas << "\t\t\tmodifier = { }\n";
			ideas << "\t\t}\n";
		}

		if (with_picture.contains(culture))
		{
			continue;
		}
		const auto group = culture_groups.GetGroup(culture);
		for (const auto& relative: with_picture)
		{
			if (group && culture_groups.GetGroup(relative) == group)
			{
				pictures << "\tspriteType = {\n";
				pictures << "\t\tname = \"GFX_idea_culture_" << culture << "\"\n";
				pictures << "\t\ttexturefile = \"gfx/interface/culture/culture_" << relative << ".dds\"\n";
				pictures << "\t}\n";
				break;
			}
		}
	}
	ideas << "\t}\n}\n";
	pictures << "}\n";

	for (const std::string language:
		 {"braz_por", "english", "french", "german", "italian", "japanese", "polish", "russian", "simp_chinese", "spanish"})
	{
		const auto language_folder = output_folder / "localisation" / language;
		const std::set<std::string> with_name =
			 FindCultures(language_folder / ("cultures_l_" + language + ".yml"), R"(\n culture_(\w+?):)");

		std::ofstream names = OpenOutput(language_folder / ("converted_cultures_l_" + language + ".yml"));
		names << "\xEF\xBB\xBFl_" << language << ":\n";
		for (const auto& culture: used_cultures)
		{
			if (with_name.contains(culture))
			{
				continue;
			}
			auto name = vic2_localisations.getTextInLanguage(culture, language);
			if (!name || name->empty())
			{
				name = vic2_localisations.getTextInLanguage(culture, "english");
			}
			names << " culture_" << culture << ":0 \"" << name.value_or(culture) << "\"\n";
			names << " culture_" << culture << "_desc:0 \"$primary_culture$: §Y$culture_" << culture << "$§!\"\n";
		}
	}
}
