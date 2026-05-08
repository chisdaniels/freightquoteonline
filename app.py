from flask import Flask, render_template, request, redirect, url_for
from utils.freight import get_quotes, validate_quote_form

app = Flask(__name__)


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@app.route("/quote", methods=["POST"])
def quote():
    form = request.form
    errors = validate_quote_form(form)
    if errors:
        return render_template("index.html", errors=errors, form=form)

    quotes = get_quotes(
        origin_zip=form["origin_zip"],
        dest_zip=form["dest_zip"],
        weight=int(form["weight"]),
        length=int(form["length"]),
        width=int(form["width"]),
        height=int(form["height"]),
        freight_class=form["freight_class"],
        pickup_date=form["pickup_date"],
        liftgate_pickup=bool(form.get("liftgate_pickup")),
        liftgate_delivery=bool(form.get("liftgate_delivery")),
        residential_delivery=bool(form.get("residential_delivery")),
    )
    return render_template("results.html", quotes=quotes, form=form)


if __name__ == "__main__":
    app.run(debug=True)
