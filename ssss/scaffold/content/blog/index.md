Title: Blog
Description: Blog posts
changefreq: weekly
priority: 1.0

# Blog

A collection of writings.

## Posts

{% for post in posts("blog") -%}
- [{{ post.title | markdown_escape }}]({{ post.page_url }}){% if post.date %} &mdash; {{ post.date | readable_date }}{% endif %}
{% endfor %}
