Title: {{ topic.title }}

# {{ topic.title | markdown_escape }}

{% for post in posts("blog", topic=topic.title) -%}
- [{{ post.title | markdown_escape }}]({{ post.page_url }}){% if post.date %} &mdash; {{ post.date | readable_date }}{% endif %}
{% endfor %}
