import os
import click
from app import create_app
from app.extensions import db
from app.services.seeder import seed_database

env_mode = os.getenv('FLASK_ENV', 'development')
app = create_app(env_mode)


@app.cli.command("seed")
def seed_command():
    """Seed default templates, legal resources, and administrative accounts."""
    with app.app_context():
        db.create_all()
        seed_database()
        click.echo("LegalEase PK database successfully seeded.")


@app.cli.command("reset-admin")
def reset_admin_command():
    """Reset the seeded administrator password from ADMIN_EMAIL / ADMIN_PASSWORD."""
    from app.models import User
    with app.app_context():
        admin_email = os.getenv('ADMIN_EMAIL', 'admin@legalease.pk').strip().lower()
        admin_pass = os.getenv('ADMIN_PASSWORD', 'AdminPassword123!')
        user = User.query.filter_by(email=admin_email).first()
        if not user:
            user = User(name='LegalEase Administrator', email=admin_email, role='admin', preferred_language='en')
            db.session.add(user)
        user.role = 'admin'
        user.set_password(admin_pass)
        db.session.commit()
        click.echo(f"Admin account '{admin_email}' password reset successfully.")


if __name__ == '__main__':
    with app.app_context():
        # Ensure database tables exist and seed initial data
        try:
            db.create_all()
            seed_database()
        except Exception as e:
            app.logger.warning(f"Auto-migration/seed note: {e}")

    port = int(os.getenv('PORT', 5000))
    host = os.getenv('HOST', '127.0.0.1')
    debug_mode = os.getenv('DEBUG', 'True').lower() in ('true', '1', 't')
    
    print(f"==================================================")
    print(f" Starting LegalEase PK - Pakistan LegalTech Web App")
    print(f" URL: http://{host}:{port}")
    print(f" Language Support: English & Urdu (RTL)")
    print(f" Admin Account: {os.getenv('ADMIN_EMAIL', 'admin@legalease.pk')}")
    print(f"==================================================")

    app.run(host=host, port=port, debug=debug_mode)
