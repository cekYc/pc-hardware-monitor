def tr_number(value, digits=1):
    """Sayıyı Türkçe biçimde yazar: 1234.5 -> 1.234,5 (sondaki ,0 atılır)."""
    text = f"{value:,.{digits}f}"
    text = text.replace(",", "\0").replace(".", ",").replace("\0", ".")
    if "," in text:
        text = text.rstrip("0").rstrip(",")
    return text


def tr_memory(mb):
    return f"{tr_number(mb / 1024)} GB" if mb >= 1024 else f"{tr_number(mb, 0)} MB"


def tr_duration(seconds):
    minutes = int(seconds) // 60
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours} sa {minutes} dk"
    if minutes:
        return f"{minutes} dk"
    return f"{int(seconds)} sn"
