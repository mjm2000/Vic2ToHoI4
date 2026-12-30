#include "src/OutHoi4/OutHistoryDigest.h"
#include "external/common_items/Log.h"
#include "src/HOI4World/HoI4Country.h"
#include "src/OutHoi4/HistoryScripts.h"
#include <fstream>



namespace
{

// Writes "name": { "key": value, ... } for values that are JSON already.
void outputObject(std::ostream& output, const std::string& name, const std::map<std::string, std::string>& entries)
{
	output << ",\n" << helpers::asJson(name) << ": {";
	std::string separator = "\n";
	for (const auto& [key, value]: entries)
	{
		output << separator << '\t' << helpers::asJson(key) << ": " << value;
		separator = ",\n";
	}
	output << "\n}";
}

} // namespace


void outputHistoryDigest(const Vic2::World& sourceWorld,
	 const HoI4::World& destWorld,
	 const Mappers::ProvinceMapper& provinceMapper,
	 const Configuration& theConfiguration)
{
	const auto path = "output" / std::filesystem::path(theConfiguration.getOutputName()) / "history_digest.json";
	std::ofstream output(path);
	if (!output.is_open())
	{
		Log(LogLevel::Warning) << "Could not create " << path.string() << ", nothing about the history will be added.";
		return;
	}
	const auto savePath = std::filesystem::absolute(theConfiguration.getInputFile()).u8string();
	output << "{\n\"save\": " << helpers::asJson(std::string(savePath.begin(), savePath.end()));
	output << ",\n\"save_date\": \"" << sourceWorld.getDate() << '"';
	output << ",\n\"start_date\": \"" << destWorld.getDate() << '"';

	std::map<std::string, std::string> tags;
	for (const auto& [tag, country]: destWorld.getCountries())
	{
		if (!country->getOldTag().empty())
		{
			tags.emplace(tag, helpers::asJson(country->getOldTag()));
		}
	}
	outputObject(output, "countries", tags);

	std::map<std::string, std::string> names;
	std::map<std::string, std::string> adjectives;
	for (const auto& [tag, country]: sourceWorld.getCountries())
	{
		if (const auto& name = country.getName("english"); name)
		{
			names.emplace(tag, helpers::asJson(*name));
		}
		if (const auto& adjective = country.getAdjective("english"); adjective)
		{
			adjectives.emplace(tag, helpers::asJson(*adjective));
		}
	}
	// Countries that are gone, and their cores, are no longer in the source world. The scripts find the cores in the save, but need the names from here.
	const auto& localisations = sourceWorld.getLocalisations();
	const std::string letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
	for (const char first: letters.substr(0, 26))
	{
		for (const char second: letters)
		{
			for (const char third: letters)
			{
				const std::string tag{first, second, third};
				const auto name = localisations.getTextInLanguage(tag, "english");
				const auto adjective = localisations.getTextInLanguage(tag + "_ADJ", "english");
				if (names.contains(tag) || !name || !adjective)
				{
					continue;
				}
				names.emplace(tag, helpers::asJson(*name));
				adjectives.emplace(tag, helpers::asJson(*adjective));
			}
		}
	}
	outputObject(output, "names", names);
	outputObject(output, "adjectives", adjectives);

	std::map<std::string, std::string> states;
	const auto& provinceToState = destWorld.getProvinceToStateIDMap();
	for (const auto& [provinceNumber, province]: sourceWorld.getProvinces())
	{
		for (const auto hoi4Province: provinceMapper.getVic2ToHoI4ProvinceMapping(provinceNumber))
		{
			if (const auto state = provinceToState.find(hoi4Province); state != provinceToState.end())
			{
				states.emplace(std::to_string(provinceNumber), std::to_string(state->second));
				break;
			}
		}
	}
	outputObject(output, "states", states);
	output << "\n}\n";
}
