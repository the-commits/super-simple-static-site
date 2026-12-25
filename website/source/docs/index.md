Title: Documentation
Description: Everything that ssss can do, one subject on each page

# Documentation

New here? Read [getting started](/docs/getting-started.html).
{% for group, names in site.guides.items() %}
## {{ group }}

{% for name in names %}{% for guide in posts("docs") if guide.url == "/docs/" ~ name ~ ".html" -%}
- [{{ guide.title | markdown_escape }}]({{ guide.page_url }}): {{ guide.description | markdown_escape }}
{% endfor %}{% endfor %}
{% endfor %}
