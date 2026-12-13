# Prediction extraction audit

**564 of 564 predictions** from `predictions_unchecked.jsonl`, graded by `gpt-6-luna`.

Reasoning: `medium` for selection; `high` for standalone statements.

**Selection:** 528 good or perfect. **Standalone statements:** 544 passed, 2 unclear.

Selection uses the statement to identify the claim and the quote to grade it. Statements are checked against the quote in the context of the full article and its publication date. This audit does not measure missed predictions or whether forecasts came true.

| Dimension | Grade | Count | Share of predictions |
| --- | --- | ---: | ---: |
| Prediction selection | perfect | 250 | 44.3% |
| Prediction selection | good | 278 | 49.3% |
| Prediction selection | acceptable | 10 | 1.8% |
| Prediction selection | failed | 26 | 4.6% |
| Standalone statement | pass | 544 | 96.5% |
| Standalone statement | fail | 18 | 3.2% |
| Standalone statement | unclear | 2 | 0.4% |

Up to four standalone `fail` examples and two per other grade.

## Prediction selection examples

### Perfect — `IMP-1992-03-02-a-i0035:2`

**Original quote (fr):**

> Les élections générales, dont la date n'a pas encore été officiellement fixée, pourraient avoir lieu le 9 avril. Or l'Armée républicaine irlandaise a averti le gouvernement britannique il y a plusieurs semaines : l'Ulster sera à l'ordre du jour de la campagne électorale.

**Why:** The quote says the general elections “could take place on 9 April,” making the selected date a specific, uncertain forecast about a newsworthy election.

### Perfect — `indeplux-1930-09-13-a-i0012:1`

**Original quote (fr):**

> La seconde raison de l’incapacité du Reich à mettre de l’ordre dans ses finances est qu’on a imposé à l’Allemagne, en 1919, un régime parlementaire, d’origine anglo-française, qui lui convient comme une bavette à un éléphant. Avec ses partis innombrables — il y en avait quatorze dans l’ancien Reichstag, il y en aura probablement vingt au moins dans ie prochain — liés par une discipline de fer, le régime parlementaire est pratiquement impossible.

**Why:** The quote says there will “probably be twenty at least in the next” Reichstag, a specific and genuinely uncertain forecast about the number of parties in a politically significant future assembly.

### Good — `FZG-1989-11-08-a-i0141:6`

**Original quote (de):**

> Am Freitag im Westen und Süden wahrscheinlich ziemlich sonnig, im Flachland zum Teil neblig.

**Why:** The quote forecasts that it will probably be fairly sunny in the west and south on Friday, a genuinely uncertain and observable weather outcome, though it is relatively narrow in scope.

### Good — `JDG-1945-12-29-a-i0020:1`

**Original quote (fr):**

> Le général de Gaulle quittera Paris la semaine prochaine, pour ut) voyage de vacances. Il assistera au mariage de sa fille, qui aura lieu le 3 janvier. Puis il rentrera dans la capitale française pour la réouverture du Parlement, le 14 janvier.

**Why:** The quote explicitly forecasts that de Gaulle “quittera Paris la semaine prochaine” for a vacation, a specific and observable planned trip whose realization was uncertain, though it is a relatively narrow outcome.

### Acceptable — `FZG-1996-01-06-a-i0029:1`

**Original quote (de):**

> Aber sie haben nicht verstanden, dass die Kommunistische Partei nur noch eine Etikette ist, dass sie die marxistisch-leninistische Ideologie preisgibt, kein wirtschaftliches Programm hat und im Moment nicht einmal den Reformkurs ändern will. Getreu den Reden ihres Parteiführers Guennadi Zyuganov predigen die Kommunisten einen starken Staat hauptsächlich in der Absicht, um aussenpolitisch das Reich wiederherzustellen. Dieser Zwiespalt zwischen politischen Parolen und wirtschaftlichen Zielen wird die Diskussion bis zu den Präsidentenwahlen vom Juni 1996 prägen.

**Why:** The quote predicts that the contradiction “wird die Diskussion bis zu den Präsidentenwahlen … prägen,” a genuinely uncertain political development, but the broad phrase “shape the discussion” leaves its observable extent unclear.

### Acceptable — `obstbaufreund-2018-08-01-a-i0019:1`

**Original quote (de):**

> Von grolZer Bedeutung ist auch die Sortenwahl. Es sollte eine schnellwuchsige und mindestens 12-fach mehltauresistente Sorte sein, weil es viele Rassen dieses pilzlichen Erregers bei Spinat gibt. Eine sehr empfehlenswerte Sorte ist zum Beispiel die F1-i-lvbride ’Andromeda’ mit 15-facher Mehltauresistenz, einer schnellen Entwicklung im Spätsommer und guten Winterhärte fiir eine weitere Ernte im folgenden Frühjahr.

**Why:** The phrase “good winter hardiness for a further harvest in the following spring” supports an implied, observable future harvest, though it describes suitability rather than clearly predicting that the harvest will occur.

### Failed — `freeeurope-1942-01-02-a-i0004:1`

**Original quote (en):**

> There is no doubt that Germany has for months been urging Japan to enter the war against the two English-speaking nations, and probably also against Soviet Russia. But Japan, preferring not to complicate her task for the time being, and knowing that she was immune from Russian action until next spring, has attacked only the first two Powers.

**Why:** The quote says Japan acted while “knowing that she was immune from Russian action until next spring,” using Soviet non-action as a premise for Japan’s choice rather than forecasting that it would occur.

### Failed — `lauto-1918-04-03-a-i0018:1`

**Original quote (en):**

> The Kentucky Derby Racing seems to be flourishing like thè green bay tree.fin America, particularly in iKentucky. A splendid list of nominations — se vent y in number — has been received for the Derby. The majority.o.f the best-class two-y'e.ar-oids of last year have engagements, while with a Canadien and a Cubain among ihe owoers represen-fed the field is likely to be of quitte a cosmopo-litan character.

**Why:** The quote says a Canadian and a Cuban are already “among the owners represented” and only forecasts that the field will likely be cosmopolitan; it does not predict that both will have horses in the actual race field.

## Standalone statement examples

### Pass — `FChiffres-1960-06-13-a-i0001:7`

**Original quote (fr):**

> Depuis de nombreuses années, la CCI se penche sur ce problème et elle a fait de nombreuses propositions, comme son cours de traitement équitable des placements à l'étranger qui vise à favoriser le développement des courants de capitaux privés. À Venise, nous nous prononcerons au nom des milieux économiques sur l'Association internationale de développement dont la création est projetée dans le cadre des activités de la Banque mondiale. Il y a tout le temps de croire que la CCI appuiera chaudement cette nouvelle initiative en faveur du développement des pays économiquement défavorisés. Dans le même ordre d'idée, le Conseil émettra un avis sur le rapport provisoire que le secrétaire général des Nations Unies a fait établir récemment sur la question des placements à l'étranger.

**Publication date:** 1960-06-13

**Extracted statement:** At its Venice council meeting during 20–26 June 1960, the International Chamber of Commerce will issue an opinion on the provisional United Nations Secretary-General-commissioned report on foreign investment, including private investment sought by developing countries.

**Why:** The statement matches the ICC Council’s forecast to issue an opinion on the UN Secretary-General’s provisional foreign-investment report, and the June 20–26, 1960 period is supported by the article’s “next week” timing from June 13.

### Pass — `IMP-2002-09-25-a-i0267:1`

**Original quote (fr):**

> Le prix du paquet de cigarettes, qui a été relevé à huit reprises entre 1990 et 2001, va encore augmenter l'an prochain. Le Conseil fédéral a l'intention de procéder à une hausse de l'ordre de 20 à 30 centimes, a dit Kaspar Villiger hier devant le Conseil national en lui demandant d'accepter la révision de l'imposition du tabac.

**Publication date:** 2002-09-25

**Extracted statement:** The price of a packet of cigarettes in Switzerland will rise in 2003.

**Why:** The article says the Swiss cigarette-packet price will rise the following year, which the 25 September 2002 publication date anchors to 2003.

### Fail — `miroir_monde-1961-07-04-c-i0001:2`

**Original quote (fr):**

> Il se peut que de nouvelles précisions sur la position du GPRA. Nous soit donnée demain. En effet, Monsieur tabasse. Lancera au micro de Radio Tunis demain soir un appel aux Algériens alors à cette occasion, il sera probablement amené à donner certaines explications et peut-être certaines précisions nouvelles.

**Publication date:** 1961-07-04

**Extracted statement:** During his appeal to Algerians on Radio Tunis on the evening of 4 July 1961, Monsieur Tabasse will give at least some explanation of the GPRA's position on negotiations with France.

**Why:** The article predicts that Tabasse’s Radio Tunis appeal will take place tomorrow evening, which from the 4 July 1961 publication date means 5 July, not 4 July as stated.

### Fail — `depechetoulouse-1916-10-06-a-i0089:1`

**Original quote (fr):**

> Syndicat des Cuisiniers Les membres du syndicat des cuisiniers sont priés d'assister à la réunion qui aura lieu demain samedi 7 octobre à la Bourse du travail, a 9 li. 30. Plusieurs questions se rattachant à la vie économique. principalement à la cherté des vivres, devant être traitées à cette réunion, tous les adhérents sont priés d'Être exacts.

**Publication date:** 1916-10-06

**Extracted statement:** The Cooks' Union in Toulouse, France, will hold a meeting at the Bourse du travail at 9:30 a.m. on Saturday, 7 October 1916.

**Why:** The article supports a Cooks’ Union meeting at the Bourse du travail at 9:30 a.m. on 7 October 1916, but it does not identify the city as Toulouse or the country as France.

### Fail — `luxvolk1888-1889-08-04-a-i0008:1`

**Original quote (de):**

> Als feststehend darf nun gelten, daß der russische Zar in der zweiten Hälfte des August in Deutschland den Besuch erwidern wird, den Kaiser Wilhelm II. ihm im vorigen Jahre kurz nach seiner Thronbesteigung abgestattet hat. Der Besuch wird in Berlin erfolgen. Mit demselben werden voraussichtlich die kriegerischen Gerüchte verschwinden, mit denen in letzter Zeit das Publikum von Kartell- und Börsenblättern beunruhigt wurde.

**Publication date:** 1889-08-04

**Extracted statement:** Tsar Alexander III of Russia will make a reciprocal visit to Germany, with the visit taking place in Berlin during the second half of August 1889, in response to German Emperor Wilhelm II’s visit to Alexander III in 1888 shortly after Alexander’s accession.

**Why:** The article says Wilhelm II’s visit occurred shortly after Wilhelm’s own accession, but the statement incorrectly says it was shortly after Alexander III’s accession.

### Fail — `IMP-2001-03-15-a-i0205:1`

**Original quote (fr):**

> La Confédération pourra poursuivre sa participation aux programmes internationaux d'information en faveur des petites et moyennes entreprises (PME). Après le National, le Conseil des Etats a accepté hier sans opposition de débloquer six millions de francs pour les trois années à venir. Le principal projet est la participation au réseau des « euro info centres » de l'Union européenne.

**Publication date:** 2001-03-15

**Extracted statement:** The Swiss Confederation will continue participating in international information programmes for small and medium-sized enterprises during the three years following the Council of States’ approval of the funding on 14 March 2001.

**Why:** The article says the funding will enable the Confederation to continue participating, but does not forecast that it actually will continue, so the statement changes ability into an assured outcome.

### Unclear — `lecourrier-1819-08-27-a-i0002:2`

**Original quote (fr):**

> L'affaire de M. le duc de Cambacéres contre les créanciers de feu Mgr. le duc d'Orléans, a été plaidée de nouveau ce matin, Me Tripier a présenté, au nom des créanciers, un grand nombre de moyens de droit ; il a opposé, entre autres, comme une fin de non recevoir insurmontable, l'absence de titre. En effet, M. de Cambacérès rapporte bien un arrêté ministériel qui, en vertu d'une ordonnance du Roi, le renvoie en possession des biens que la loi de 1816 lui avait enlevés, mais il ne rapporte pas l'ordonnance sur laquelle l'arrêté est basé, ce qui, au moins, mettrait dans l'impossibilité de connaître les conditions accessoires qui peuvent être jointes à cet acte de'la volonté royale. Après-demain samedi, Me Bonnet répliquera pour M. le duc de Cambacérès, et M. Delamalle, substitut du procureur du Roi, donnera ses conclusious.

**Publication date:** 1819-08-27

**Extracted statement:** On Saturday, 28 August 1819, M. Delamalle, substitute for the King's prosecutor, will give his conclusions in the case between M. le duc de Cambacérès and the creditors of the late Duke of Orléans.

**Why:** The article forecasts that Delamalle will give his conclusions, but its timing is contradictory: from the 27 August publication date, “after tomorrow” is 29 August, while the stated Saturday is 28 August, so the intended date cannot be determined.

### Unclear — `democratiepacifique-1848-09-10-a-i0029:1`

**Original quote (fr):**

> Salle des Spectacles Concerts. : BOULEVART BONNE-NOUVELLE.
> Les délégués des corporations et des clubs sont priés de se rendre demain, dimanche, à la réunion qui aura lieu a deux heures de l'après-midi. But de la réunion: fixation définitive de la liste des candidats.

**Publication date:** 1848-09-10

**Extracted statement:** Delegates of the corporations and clubs will hold a meeting at the Salle des Spectacles-Concerts on Boulevard Bonne-Nouvelle in Paris, France, at 2 p.m. on 11 September 1848, with the stated purpose of finalizing the candidates’ list.

**Why:** The notice places the meeting “tomorrow, Sunday,” but the supplied 10 September 1848 publication date makes tomorrow 11 September, which conflicts with the stated weekday and leaves the intended date ambiguous.
