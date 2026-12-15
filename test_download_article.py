from impresso import connect
client = connect(public_api_url="https://dev.impresso-project.ch/public-api/v1")

article_id = "IMP-2014-02-24-a-i0096"
result = client.content_items.get(article_id)

transcript = result.df["text.content"][0]
print(transcript)